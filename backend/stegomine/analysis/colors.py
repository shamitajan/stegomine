"""Colors that no JPEG decoder produces, and where they are.

JPEG files store brightness and two color differences as whole numbers. Turning them into red,
green and blue gives only about a quarter of all 16.8 million colors. A picture that was opened from
a JPEG file and saved as PNG therefore holds no other color. A program that changes single values,
by replacing bits or by adding and subtracting 1, creates such impossible colors at once.

This says nothing about pictures that were resized, recolored or never stored as JPEG. They hold
impossible colors everywhere.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import cache

import numpy as np

COLOR_METHOD = (
    "Colors that the conversion from JPEG's brightness and color differences (ITU-T T.871) cannot "
    "produce, their share and their distribution over the picture."
)
# Decoders calculate with slightly different constants. A color also counts as possible when an
# error of this size before rounding explains it.
_TOLERANCE = 0.02
_ROWS = 256
_THREADS_FROM = 2_000_000
TILES = 8
FEW = 256


@cache
def possible_colors() -> np.ndarray:
    """One entry for each color, at the position red * 65536 + green * 256 + blue."""
    table = np.zeros(1 << 24, bool)
    blue, red = np.meshgrid(np.arange(-128, 128), np.arange(-128, 128), indexing="ij")
    offsets = np.stack(
        [1.402 * red, -0.344136286 * blue - 0.714136286 * red, 1.772 * blue]
    ).reshape(3, -1)
    low = np.floor(offsets + 0.5 - _TOLERANCE).astype(np.int32)
    high = np.floor(offsets + 0.5 + _TOLERANCE).astype(np.int32)
    parts = []
    for choice in np.ndindex(2, 2, 2):
        use = np.array(choice, bool)[:, None]
        # Only the few color differences that the tolerance affects need another look.
        differ = ((high != low) | ~use).all(axis=0)
        parts.append(np.where(use, high, low)[:, differ])
    offset = np.concatenate(parts, axis=1)
    # The brightnesses that keep all three values within 0 to 255.
    first, last = -offset.min(axis=0).clip(max=0), 255 - offset.max(axis=0).clip(min=0)
    place = offset[0] * 65536 + offset[1] * 256 + offset[2]
    for brightness in range(256):
        table[place[(first <= brightness) & (brightness <= last)] + brightness * 0x010101] = True
    table.flags.writeable = False
    return table


@dataclass(frozen=True)
class Run:
    """The run of pixels, in reading order, that holds most of the impossible colors."""

    start: float
    end: float
    """Position from the top, as a share of the image height."""
    inside: float
    outside: float
    """Share of impossible colors within the run and in all other pixels."""
    count: int
    """Impossible colors within the run."""
    before: int
    after: int
    """Pixels between the run and the left and right side of its first and last row. An edited strip
    ends at the side of the picture. Data usually ends somewhere within a row."""
    colored_outside: int
    """Checked pixels in the other rows that are neither gray nor impossible. Only these show that
    the rest of the picture came from a JPEG file."""
    evenness: float
    """The lowest share of any eighth of the width, divided by the share within the run."""
    calm: float | None
    calm_nearby: float | None
    """Share of pixels whose tint follows its left and right neighbors, within the run and in the
    rows next to it. JPEG stores tints smoothly, changed values make them noisy, and most edits keep
    them smooth."""


@dataclass(frozen=True)
class ColorCheck:
    pixels: int
    checked: int
    """Pixels without a 0 or 255. Decoders cut colors off there, so nothing can be said."""
    impossible: int
    gray: int
    """Checked pixels with three equal values. These are always possible."""
    unevenness: float | None
    """How much the share of impossible colors differs between parts of the picture, beyond chance.
    0 is perfectly even. None when there are too few to compare."""
    run: Run | None
    distinct: int | None = None
    """Number of different colors, or None when there are more than 256."""
    twins: tuple[float, ...] = ()
    """For planes 0 to 5, the share of these colors that differ from another one only in this bit
    of one channel. Bits that are written into a picture with few colors create such twins."""

    @property
    def colored(self) -> int:
        """Checked pixels that are neither gray nor impossible. These show a JPEG origin."""
        return self.checked - self.gray - self.impossible

    @property
    def share(self) -> float:
        """Share of impossible colors among the checked pixels that are not gray."""
        return self.impossible / max(1, self.checked - self.gray)


def _place(rgb: np.ndarray) -> np.ndarray:
    place = rgb[:, :, 0].astype(np.uint32)
    for channel in (1, 2):
        place <<= 8
        place |= rgb[:, :, channel]
    return place


def _flags(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    red, green, blue = (rgb[:, :, index] for index in range(3))
    # 0 and 255 become 255 and 254, so one comparison finds both.
    usable = (red - np.uint8(1) < 254) & (green - np.uint8(1) < 254) & (blue - np.uint8(1) < 254)
    bad = ~possible_colors()[_place(rgb)]
    bad &= usable
    return usable, bad, usable & (red == green) & (green == blue)


def _unevenness(usable: np.ndarray, bad: np.ndarray) -> float | None:
    """Compare tiles of the picture. Fewer impossible colors need larger tiles."""
    total, share = int(bad.sum()), bad.sum() / usable.sum()
    if total < 12:
        return None
    if total < 400:
        usable, bad = (
            a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2] for a in (usable, bad)
        )
    used = usable > 200
    expected = usable[used] * share
    if used.sum() < 8:
        return None
    square = float((expected**2).sum())
    chance = float(expected.sum()) * (1 - share)
    spread = float(((bad[used] - expected) ** 2).sum()) - chance
    # Two standard deviations of the spread are allowed as chance.
    spread -= 2 * float(np.sqrt(2 * square * (1 - share) ** 2 + chance))
    return float(np.sqrt(max(spread, 0.0) / square))


def _calm(parts: list[np.ndarray]) -> float | None:
    """Red minus green and blue minus green leave out most of the picture's texture."""
    calm = compared = 0
    for part in parts:
        if part.shape[1] < 3:
            continue
        values = part.astype(np.int16)
        tint = values[:, :, (0, 2)] - values[:, :, 1:2]
        bend = np.abs(tint[:, :-2] - 2 * tint[:, 1:-1] + tint[:, 2:]).max(axis=2)
        calm += int(np.count_nonzero(bend <= 1))
        compared += bend.size
    return calm / compared if compared else None


# The score of a pixel is 1 - _COST when its color is impossible and -_COST when not. The run is
# the one with the highest sum.
_COST = 0.15


def _best(scores: np.ndarray) -> tuple[int, int]:
    """First and last position of the run with the highest sum."""
    total = np.concatenate(([0.0], np.cumsum(scores)))
    lowest = np.minimum.accumulate(total)
    last = int((total - lowest)[1:].argmax()) + 1
    return int(total[:last].argmin()), last - 1


def _run(rgb: np.ndarray, usable: np.ndarray, bad: np.ndarray, gray: np.ndarray) -> Run | None:
    """`usable` and `bad` count the pixels of each row in eight equal parts of the width, and `gray`
    counts them for the whole row."""
    rows, columns = rgb.shape[:2]
    if not bad.any():
        return None
    first, last = _best((bad - _COST * usable).sum(axis=1))

    def line(row: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        good, wrong, _ = _flags(rgb[row : row + 1])
        return good[0], wrong[0], wrong[0] - _COST * good[0]

    top, bottom = line(first), line(last)
    if first == last:
        left, right = _best(top[2])
        top = tuple(part[: right + 1] for part in top)
    else:
        left = columns - 1 - int(np.cumsum(top[2][::-1]).argmax())
        right = int(np.cumsum(bottom[2]).argmax())
    checked = int(usable[first : last + 1].sum())
    count = int(bad[first : last + 1].sum())
    before, after = int(top[0][:left].sum()), int(bottom[0][right + 1 :].sum())
    checked -= before + after
    count -= int(top[1][:left].sum()) + int(bottom[1][right + 1 :].sum())
    others = int(usable.sum()) - checked
    inside = count / checked if checked else 0.0
    parts, wrong = usable[first : last + 1].sum(axis=0), bad[first : last + 1].sum(axis=0)
    compared = parts > 200
    evenness = 1.0
    if last - first > 2 and compared.any() and inside:
        evenness = float((wrong[compared] / parts[compared]).min() / inside)
    # At most one block of rows, which is enough and keeps large pictures fast.
    end_of_look = min(last, first + _ROWS)
    look = [rgb[first : first + 1, left : right + 1 if first == last else columns]]
    if last > first:
        look.append(rgb[first + 1 : end_of_look])
        look.append(rgb[last : last + 1, : right + 1])
    reach = min(_ROWS, max(8, last - first + 1))
    nearby = [rgb[max(0, first - reach) : first], rgb[last + 1 : last + 1 + reach]]
    colored = usable.sum(axis=1) - bad.sum(axis=1) - gray
    return Run(
        start=(first + left / columns) / rows,
        end=(last + (right + 1) / columns) / rows,
        inside=inside,
        outside=(int(bad.sum()) - count) / others if others else 0.0,
        count=count,
        before=before,
        after=after,
        colored_outside=int(colored[:first].sum() + colored[last + 1 :].sum()),
        evenness=evenness,
        calm=_calm(look),
        calm_nearby=_calm(nearby),
    )


def _few_colors(rgb: np.ndarray) -> tuple[int | None, tuple[float, ...]]:
    """The number of colors when there are at most 256, and the share of twins among them."""
    # Nearly every photograph has more colors in a few of its rows, which saves the long way.
    if len(np.unique(_place(rgb[:: max(1, len(rgb) // 8)]))) > FEW:
        return None, ()
    seen = np.zeros(1 << 24, bool)
    for top in range(0, len(rgb), _ROWS):
        seen[_place(rgb[top : top + _ROWS])] = True
        if np.count_nonzero(seen) > FEW:
            return None, ()
    colors = np.flatnonzero(seen)
    return len(colors), tuple(
        max(float(seen[colors ^ (1 << shift + plane)].mean()) for shift in (0, 8, 16))
        for plane in range(6)
    )


def check_colors(rgb: np.ndarray) -> ColorCheck:
    rows, columns = rgb.shape[:2]
    parts = np.linspace(0, columns, TILES + 1).round().astype(int)
    usable = np.zeros((rows, TILES), np.int64)
    bad = np.zeros((rows, TILES), np.int64)
    gray = np.zeros(rows, np.int64)

    def count(top: int) -> None:
        good, wrong, neutral = _flags(rgb[top : top + _ROWS])
        gray[top : top + _ROWS] = np.count_nonzero(neutral, axis=1)
        for part, (left, right) in enumerate(zip(parts[:-1], parts[1:], strict=True)):
            usable[top : top + _ROWS, part] = np.count_nonzero(good[:, left:right], axis=1)
            bad[top : top + _ROWS, part] = np.count_nonzero(wrong[:, left:right], axis=1)

    possible_colors()
    if rows * columns < _THREADS_FROM:
        for top in range(0, rows, _ROWS):
            count(top)
    else:
        with ThreadPoolExecutor(3, "colors") as pool:
            list(pool.map(count, range(0, rows, _ROWS)))
    checked, impossible = int(usable.sum()), int(bad.sum())
    edges = np.linspace(0, rows, TILES + 1).round().astype(int)
    tiles = [
        np.stack([a[top:end].sum(axis=0) for top, end in zip(edges[:-1], edges[1:], strict=True)])
        for a in (usable, bad)
    ]
    distinct, twins = _few_colors(rgb)
    return ColorCheck(
        pixels=rows * columns,
        checked=checked,
        impossible=impossible,
        gray=int(gray.sum()),
        unevenness=_unevenness(*tiles) if checked else None,
        run=_run(rgb, usable, bad, gray),
        distinct=distinct,
        twins=twins,
    )

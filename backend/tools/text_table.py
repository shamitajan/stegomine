"""Build the table behind the text score, `stegomine/analysis/text_pairs.py`.

    python -m tools.benchmark fetch FOLDER --set tuning ...
    python -m tools.text_table FOLDER

For each pair of characters the table says how much more often it occurs in text than in the bits
of pictures without hidden data, as a logarithm. The texts are the tuning texts of the benchmark,
and each kind counts equally. The pictures are those of the older sets, never of `validation-3` or
`test-3`, which measure the result.
"""

from __future__ import annotations

import base64
import sys
import zlib
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np

from stegomine.analysis.content import ASCII_TEXT, CHARACTERS, readable_start
from stegomine.analysis.layouts import TEXT_PLANES, layouts
from stegomine.stego.raw import RawReader

from .benchmark import catalog
from .benchmark.layouts import as_loaded

TARGET = Path(__file__).parents[1] / "stegomine" / "analysis" / "text_pairs.py"
SIZE = len(CHARACTERS)
SHORTEST, LONGEST = 6, 200
STEPS = 10
"""The table is saved in tenths."""
HEAD = '''"""How much more often two characters follow each other in text than in picture bits.

Written by `python -m tools.text_table`, do not edit. The rows are the first character and the
columns the second one, in the order of `content.CHARACTERS`. Values are ten times the logarithm to
the base 2, as signed bytes, compressed with zlib.
"""

PAIRS = (
'''


CHARACTERS_INDEX = np.full(256, -1)
CHARACTERS_INDEX[np.frombuffer(CHARACTERS, np.uint8)] = np.arange(SIZE)


def count(texts: Iterable[bytes]) -> np.ndarray:
    pairs = np.zeros((SIZE, SIZE))
    for text in texts:
        index = CHARACTERS_INDEX[np.frombuffer(text, np.uint8)]
        known = (index[:-1] >= 0) & (index[1:] >= 0)
        np.add.at(pairs, (index[:-1][known], index[1:][known]), 1)
    return pairs


def chances(pairs: np.ndarray) -> np.ndarray:
    """The chance of each second character. Unseen pairs get a little of its usual frequency."""
    pairs = pairs / pairs.sum()
    usual = pairs.sum(axis=0) + 1e-4
    usual /= usual.sum()
    extra = 1e-3 / SIZE
    return (pairs + extra * usual + 1e-9) / (pairs.sum(axis=1, keepdims=True) + extra + 1e-9 * SIZE)


def picture_starts(folder: Path, item: catalog.Item) -> list[bytes]:
    """What looks readable at the start of any layout of a picture without hidden data."""
    image = as_loaded(folder / "images" / item.sha256)
    starts = set()
    for layout in layouts(image.alpha is not None):
        if layout.planes in TEXT_PLANES and not layout.end_marker:
            start = readable_start(RawReader(image, layout).read(0, LONGEST)).encode()
            if len(start) >= SHORTEST:
                starts.add(start)
    return sorted(starts)


def build(folder: Path) -> np.ndarray:
    kinds: dict[str, list[bytes]] = {}
    for item in catalog.catalog("texts")[1]:
        if item.set == "tuning" and item.group != "UTF-8":
            text = catalog.read(folder, item, "texts")[:200_000]
            kinds.setdefault(item.group, []).append(ASCII_TEXT.sub(b"\0", text))
    counted = [count(texts) for texts in kinds.values()]
    written = chances(sum(pairs / pairs.sum() for pairs in counted))
    items = [item for item in catalog.catalog()[1] if not item.set.endswith("-3")]
    with ProcessPoolExecutor() as pool:
        found = pool.map(partial(picture_starts, folder), items, chunksize=16)
        pictured = chances(count(start for starts in found for start in starts))
    # Random bytes follow any other with this chance, whatever was seen in the pictures.
    values = np.log2(written) - np.log2(np.maximum(pictured, 1 / 256))
    return np.clip(np.rint(values * STEPS), -127, 127).astype(np.int8)


def source(table: np.ndarray) -> str:
    packed = base64.b64encode(zlib.compress(table.tobytes(), 9)).decode()
    lines = [f'    "{packed[start : start + 92]}"\n' for start in range(0, len(packed), 92)]
    return HEAD + "".join(lines) + ")\n"


if __name__ == "__main__":
    TARGET.write_text(source(build(Path(sys.argv[1]))), "utf-8")
    print(f"{TARGET} was written")

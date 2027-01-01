"""Compare how two versions search for hidden text, from two results of `evaluate`."""

from __future__ import annotations

from collections.abc import Callable
from statistics import median

from .evaluate import (
    CATEGORIES,
    CLASSES,
    HIDDEN,
    PALETTE_FILES,
    POSITIONS,
    TEXT_KINDS,
    TEXT_LENGTHS,
    TEXTS,
)
from .evaluate_report import SCORE, UNREADABLE, _score
from .metrics import Rate, Row, rate
from .report import _percent, _table

OTHER = ("UTF-8", "Base64", *UNREADABLE)
ORDINARY = tuple(kind for kind in TEXT_KINDS if kind not in OTHER)
"""Kinds of text that the points for pairs of ASCII characters are made for."""
BROKEN = ("every 5th value", "scattered")
"""Here the text is not one piece. The search is not made to find it."""
ELSEWHERE = tuple(name for name in POSITIONS[1:] if name not in BROKEN)
LONG = 40

Keep = Callable[[str, int, str], bool]
Result = tuple[dict, list[Row]]


def _wrong(row: Row) -> bool:
    return bool(row["wrong"])


def _found(row: Row) -> bool:
    return row["found"]


class _Version:
    def __init__(self, result: Result) -> None:
        self.header, rows = result
        self.texts = [row for row in rows if "text" in row]
        self.clean = [row for row in rows if "text" not in row and row["case"] is None]
        self.hidden = [row for row in rows if row.get("case") is not None]

    def select(self, keep: Keep, category: str | None = None) -> list[Row]:
        return [
            row
            for row in self.texts
            if keep(*TEXTS[row["text"]]) and category in (None, row["category"])
        ]

    def false(self, category: str | None = None) -> Rate:
        return rate([r for r in self.clean if category in (None, r["category"])], _wrong)


def _pair(versions: list[_Version], keep: Keep, category: str | None = None) -> list[str]:
    return [_percent(rate(v.select(keep, category), _found).value) for v in versions]


HEAD = [
    "",
    "Recall before",
    "Recall now",
    "False negatives before",
    "Now",
    "False positives before",
    "Now",
    "F1 before, half",
    *(f"{name}, now" for name in SCORE),
]


def _scores(versions: list[_Version], parts: list[tuple[str, Keep, str | None]]) -> list[list[str]]:
    body = []
    for name, keep, category in parts:
        recall = [rate(version.select(keep, category), _found) for version in versions]
        wrong = [version.false(category) for version in versions]
        if recall[0].total:
            body.append(
                [
                    name,
                    _percent(recall[0].value),
                    str(recall[1]),
                    *(f"{item.total - item.count:,}" for item in recall),
                    *(f"{item.count} of {item.total:,}" for item in wrong),
                    _score(recall[0], wrong[0])[1],
                    *_score(recall[1], wrong[1]),
                ]
            )
    return body


def compare(old: Result, new: Result) -> str:
    versions = [_Version(old), _Version(new)]
    before, after = versions

    def key(row: Row) -> tuple:
        return row["image"], row["category"], row.get("case"), row.get("text"), row["pixels"]

    if [key(row) for row in old[1]] != [key(row) for row in new[1]]:
        raise SystemExit("The two results do not hold the same trials.")

    def ordinary(kind: str, length: int, position: str) -> bool:
        return kind in ORDINARY and position in ELSEWHERE

    def long(kind: str, length: int, position: str) -> bool:
        return ordinary(kind, length, position) and length >= LONG

    def readable(kind: str, length: int, position: str) -> bool:
        return kind not in UNREADABLE and position in ELSEWHERE

    lines = [
        f"{before.header['set']} set, commit {before.header['commit'][:7]} against "
        f"{after.header['commit'][:7]}. {len(after.texts):,} pictures with one text, "
        f"{len(after.clean):,} unchanged ones and {len(after.hidden):,} with other hidden data.",
        "",
        "Found: at least half of the text is reported in one piece. False positives: unchanged "
        "pictures in which any text is reported. Precision and F1 are given for the case that half "
        "of all pictures hold such a text, and that 1 of 100 does. Ranges are 95% confidence "
        "intervals. Unless a table says otherwise, the texts are ordinary ones "
        f"({', '.join(ORDINARY)}) of all lengths in one piece after the first pixel.",
        "",
        "## Overall",
        "",
    ]
    lines += _table(
        HEAD,
        _scores(
            versions,
            [
                ("after the first pixel", ordinary, None),
                (f"the same, {LONG} characters or more", long, None),
                ("the same, UTF-8 and Base64 included", readable, None),
                ("from the first pixel", lambda k, n, p: k in ORDINARY and p == POSITIONS[0], None),
                ("not in one piece", lambda k, n, p: k in ORDINARY and p in BROKEN, None),
            ],
        ),
    )
    lines += ["## By position", ""]
    lines += _table(
        HEAD,
        _scores(
            versions,
            [
                (position, lambda k, n, p, q=position: k in ORDINARY and p == q, None)
                for position in POSITIONS
            ],
        ),
    )
    names = [view.name for view in CATEGORIES if any(r["category"] == view.name for r in old[1])]
    lines += ["## By picture category", ""]
    lines += _table(HEAD, _scores(versions, [(name, ordinary, name) for name in names]))
    files = [
        str(rate([r for r in v.clean if r["category"] == PALETTE_FILES], _wrong)) for v in versions
    ]
    lines += [f"{PALETTE_FILES}, unchanged only: {files[0]} before, {files[1]} now.", ""]

    lines += ["## By length and by kind", "", "Recall before, and now.", ""]
    body = [
        [
            f"{length} characters",
            *_pair(versions, lambda k, n, p, q=length: ordinary(k, n, p) and n == q),
        ]
        for length in TEXT_LENGTHS
    ]
    lines += _table(["Ordinary texts", "Before", "Now"], body)
    readable_kinds = [kind for kind in TEXT_KINDS if kind not in UNREADABLE]
    body = []
    for kind in readable_kinds:
        every = [lambda k, n, p, q=kind: k == q and p in ELSEWHERE]
        every.append(lambda k, n, p, q=kind: k == q and p in ELSEWHERE and n >= LONG)
        body.append([kind, *(cell for keep in every for cell in _pair(versions, keep))])
    lines += _table(
        ["Kind", "Before", "Now", f"Before, {LONG} or more", f"Now, {LONG} or more"], body
    )

    lines += ["## Recall now by position and length, ordinary texts", ""]
    body = [
        [
            q,
            *(
                _pair(versions, lambda k, n, p, q=q, m=m: k in ORDINARY and p == q and n == m)[1]
                for m in TEXT_LENGTHS
            ),
        ]
        for q in POSITIONS
    ]
    lines += _table(["Position", *map(str, TEXT_LENGTHS)], body)
    lines += [f"## Recall now by position and kind, {LONG} characters or more", ""]
    body = [
        [
            q,
            *(
                _pair(versions, lambda k, n, p, q=q, m=m: k == m and p == q and n >= LONG)[1]
                for m in readable_kinds
            ),
        ]
        for q in POSITIONS
    ]
    lines += _table(["Position", *readable_kinds], body)

    hits = [row for row in after.select(ordinary) if row["found"]]
    lines += [
        f"Of the texts found after the first pixel, {rate(hits, lambda r: r['whole'])} are whole "
        f"and {rate(hits, lambda r: r['exact'])} are reported from exactly their first character.",
        "",
        "## Other hidden data",
        "",
        "Pictures in which a text is reported that is not there, or the hidden text that repeats.",
        "",
    ]
    body = []
    for kind in CLASSES:
        for text in (False, True):
            rows = [
                [
                    r
                    for r in v.hidden
                    if HIDDEN[r["case"]].kind == kind and HIDDEN[r["case"]].text == text
                ]
                for v in versions
            ]
            if rows[0]:
                show = [str(rate(part, _wrong)) for part in rows]
                seen = [_percent(rate(part, _found).value) if text else "" for part in rows]
                body.append([kind + (", a text" if text else ", random data"), *show, *seen])
    lines += _table(
        ["Hidden data", "Wrong text before", "Now", "Hidden text read before", "Now"], body
    )

    pairs = list(zip(old[1], new[1], strict=True))
    lost = [one for one, two in pairs if one["found"] and not two["found"]]
    started = sum(
        one["reported"] != two["reported"][: len(two["reported"]) - two["elsewhere"]]
        for one, two in pairs
    )
    large = [row for row in after.clean if row["pixels"] > 300_000]
    speed = median(r["elsewhere_seconds"] / r["pixels"] * 1e6 for r in large) if large else 0
    lines += [
        "## Regressions",
        "",
        f"Texts that were found before and are not found now: {len(lost)}. Pictures in which the "
        f"search from the first pixel gives another result: {started} of {len(pairs):,}.",
        "",
        f"The new search takes {speed:.2f} s for each megapixel (middle value, with all "
        "processors in use).",
    ]
    return "\n".join(lines)

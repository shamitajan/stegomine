"""Tables in Markdown from the results of `repeats`."""

from __future__ import annotations

from collections.abc import Callable
from statistics import median
from typing import Any

from .evaluate import HIDDEN
from .evaluate_report import SCORE, _score
from .metrics import Rate, Row, alarm, rate
from .repeats import (
    APART,
    CASES,
    COPIES,
    EVEN,
    NATURAL,
    OLDER,
    PLACE,
    RANDOM,
    SIZE,
    SPREAD,
    STRUCTURED,
    VIEWS,
    WAY,
    Repeated,
)
from .report import _percent, _table

CORE = 64
"""Shorter blocks are shown on their own. The search is not made for them."""
NEARBY = 16
"""Around a copy that stands alone, some bits are equal by chance. So many are no mistake."""


def right(row: Row) -> dict[str, Any] | None:
    """The first find that shows the hidden data, with at least half of its area on it."""
    case = CASES[row["case"]]
    for find in row["finds"]:
        if not set(find["planes"]) & set(case.planes) or not set(find["channels"]) & set(
            case.channels
        ):
            continue
        area = sum(end - start + 1 for start, end in find["spans"])
        both = sum(
            max(0, min(end, stop) - max(start, begin) + 1)
            for start, end in find["spans"]
            for begin, stop in row["spans"]
        )
        if both >= area / 2:
            return find
    return None


def _found(row: Row) -> bool:
    return right(row) is not None


def _reported(row: Row) -> bool:
    return bool(row["finds"])


def _core(case: Repeated) -> bool:
    return case.size >= CORE and case.topic != WAY


def _length(row: Row, find: dict[str, Any]) -> bool:
    slack = NEARBY if CASES[row["case"]].spread in (APART, EVEN) else 0
    return abs(find["bits"] - row["bits"]) <= slack


def _copies(row: Row, find: dict[str, Any]) -> bool:
    case = CASES[row["case"]]
    return not case.copies or abs(find["copies"] - case.copies) <= max(0.5, 0.05 * case.copies)


def _ends(row: Row, find: dict[str, Any]) -> bool:
    """Whether the first and the last pixel are right, give or take one block."""
    case = CASES[row["case"]]
    block = row["bits"] / len(case.channels) / len(case.planes)
    if find["parts"] > len(find["spans"]):
        return abs(find["spans"][0][0] - row["spans"][0][0]) <= block
    return all(
        abs(mine - truth) <= block
        for mine, truth in (
            (find["spans"][0][0], row["spans"][0][0]),
            (find["spans"][-1][1], row["spans"][-1][1]),
        )
    )


DETAILS: tuple[tuple[str, Callable[[Row, dict[str, Any]], bool]], ...] = (
    ("Block length right", _length),
    ("Number of copies right", _copies),
    ("Bit plane right", lambda row, find: find["planes"] == sorted(CASES[row["case"]].planes)),
    ("Channels right", lambda row, find: find["channels"] == CASES[row["case"]].channels),
    ("Start and end right", _ends),
)


def _details(rows: list[Row]) -> list[str]:
    pairs = [(row, find) for row in rows if (find := right(row))]
    return [
        _percent(Rate(sum(check(*pair) for pair in pairs), len(pairs)).value)
        for _, check in DETAILS
    ]


def render(header: dict, rows: list[Row]) -> str:
    clean = [row for row in rows if row["kind"] == "clean"]
    once = [row for row in rows if row["kind"] == "once"]
    made = [row for row in rows if row["kind"] == "natural"]
    hidden = [row for row in rows if row["kind"] == "hidden"]
    older = [row for row in rows if row["kind"] == "older"]
    names = [view.name for view in VIEWS if any(row["category"] == view.name for row in clean)]
    core = [row for row in hidden if _core(CASES[row["case"]])]

    def of(part: list[Row], name: str) -> list[Row]:
        return part if name == "all" else [row for row in part if row["category"] == name]

    lines = [
        f"STEGOMINE {header['version']}, commit {header['commit']}"
        f"{', with changes' if header.get('changed') else ''}. Sets: {header['set']}. "
        f"Evidence limit: {header['limit'] or 'the one of the application'}.",
        "",
        "## Pictures without repeated data",
        "",
        "Every find here is wrong.",
        "",
    ]
    body = [
        [name, *(str(rate(of(part, name), _reported)) for part in (clean, once, made))]
        for name in (*names, "all")
    ]
    lines += _table(
        ["Category", "Unchanged", "Hidden data that does not repeat", "Repeats by nature"], body
    )
    body = [
        [kind, str(rate([row for row in made if row["natural"] == kind], _reported))]
        for kind in NATURAL
    ]
    lines += _table(["Repeats by nature", "Wrong finds"], body)

    lines += [
        "## Repeated data by category",
        "",
        f"Blocks of {CORE} bytes or more that replace bits. A find only counts when it is at the "
        "right place, in the right plane and channel. Precision and F1 use the wrong finds in "
        "unchanged pictures.",
        "",
    ]
    body = []
    for name in (*names, "all"):
        found, wrong = rate(of(core, name), _found), rate(of(clean, name), _reported)
        if found.total:
            share = _percent(1 - found.value)
            body.append([name, str(found), share, str(wrong), *_score(found, wrong)])
    head = ["Category", "Recall", "False negatives", "False positives", *SCORE]
    lines += _table(head, body)

    lines += ["Recall for random and for structured blocks, and for blocks under 64 bytes.", ""]
    groups = (
        [row for row in core if CASES[row["case"]].payload == RANDOM],
        [row for row in core if CASES[row["case"]].payload != RANDOM],
        [row for row in hidden if CASES[row["case"]].size < CORE],
    )
    body = [[name, *(str(rate(of(part, name), _found)) for part in groups)] for name in names]
    body.append(["all", *(str(rate(part, _found)) for part in groups)])
    lines += _table(["Category", "Random blocks", "Structured blocks", "Under 64 bytes"], body)

    lines += ["What a find says about the data, when it is right.", ""]
    body = [[name, *_details(of(core, name))] for name in (*names, "all")]
    lines += _table(["Category", *(name for name, _ in DETAILS)], body)

    for topic in (SIZE, COPIES, SPREAD, PLACE, STRUCTURED, WAY):
        lines += [f"## By {topic}", ""]
        body = []
        for number, case in enumerate(CASES):
            mine = [row for row in hidden if row["case"] == number]
            if case.topic == topic and mine:
                body.append([case.name, str(rate(mine, _found)), *_details(mine)])
        lines += _table(["Hidden data", "Recall", *(name for name, _ in DETAILS)], body)

    lines += ["## By category and case", "", "Recall in each category.", ""]
    body = []
    for number, case in enumerate(CASES):
        mine = [row for row in hidden if row["case"] == number]
        cells = [_percent(rate(of(mine, name), _found).value) for name in names]
        body.append([case.name, *cells])
    lines += _table(["Hidden data", *names], body)

    tested = header["pixel_tests"]
    lines += ["## The cases of `evaluate`", ""]
    lines += [
        "These were also measured with 1.5.0. Any alarm means the older pixel tests."
        if tested
        else "The older pixel tests did not run.",
        "",
    ]
    head = ["Hidden data", "Says that data repeats"]
    checks = [_reported]
    if tested:
        head += ["Any alarm of the pixel tests", "Either"]
        checks += [alarm, lambda row: alarm(row) or _reported(row)]
    body = [
        [HIDDEN[number].name, *(str(rate(mine, check)) for check in checks)]
        for number in OLDER
        if (mine := [row for row in older if row["case"] == number])
    ]
    body += [
        [name, *(str(rate(of(older, name), check)) for check in checks)] for name in (*names, "all")
    ]
    if older:
        lines += _table(head, body)
    seconds = sorted(row["seconds"] for row in clean)
    lines.append(
        f"Time of the search for a picture of half a megapixel: {median(seconds):.3f} s in the "
        f"middle, {seconds[-1]:.3f} s at most."
    )
    return "\n".join(lines)

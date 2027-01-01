"""Tables in Markdown from the results of `evaluate`."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable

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
from .metrics import Rate, Row, alarm, f1, precision, rate
from .report import _percent, _table

UNREADABLE = ("compressed bytes",)


def _score(found: Rate, wrong: Rate) -> list[str]:
    """Precision and F1 when half, and when 1 of 100, of all pictures hold data."""
    cells = []
    for common in (0.5, 0.01):
        right = precision(found.value, wrong.value, common)
        cells += [_percent(right), _percent(f1(right, found.value))]
    return cells


SCORE = ["Precision, half", "F1, half", "Precision, 1%", "F1, 1%"]


def _new(row: Row) -> bool:
    """An alarm that the unchanged picture did not raise."""
    return alarm(row) and not row["before"]


def _right_plane(row: Row) -> bool:
    planes = HIDDEN[row["case"]].planes
    return any(place[1] in planes for place in row["places"])


def _median(values: Iterable[float]) -> float:
    values = sorted(values)
    return values[len(values) // 2]


def _clean_tables(clean: list[Row], files: list[Row], names: list[str]) -> list[str]:
    lines = ["## Unchanged pictures", ""]
    tests = list(clean[0]["levels"])
    by = defaultdict(list)
    for row in clean:
        by[row["category"]].append(row)
    body = []
    for name, rows in (*((name, by[name]) for name in names), ("all", clean)):
        body.append(
            [
                name,
                str(rate(rows, alarm)),
                *(_percent(rate(rows, lambda r, t=t: alarm(r, t)).value) for t in tests),
                str(rate(rows, lambda r: "text" in r["reported"])),
                str(sum(any(kind != "text" for kind in r["reported"]) for r in rows)),
            ]
        )
    head = ["Category", "False alarms of the pixel tests", *tests]
    lines += _table([*head, "Text wrongly reported", "Other data wrongly reported"], body)
    if files:
        tested = sum(row["pixel_tests"] for row in files)
        wrong = rate(files, alarm)
        lines += [
            f"{PALETTE_FILES}: {len(files):,} files went through the whole analysis. The pixel "
            f"tests ran for {tested} of them. Any anomaly: {wrong}.",
            "",
        ]
    return lines


def _class_tables(rows: list[Row], false: dict[str, Rate], names: list[str]) -> list[str]:
    lines = ["## Hidden data by class", ""]
    lines += [
        "Recall counts every alarm of a pixel test. All cases of a class count equally, so it "
        "depends on the chosen amounts. `New` counts only pictures that raise no alarm unchanged. "
        "`Right plane` is the share of them that is right when an alarm names planes, and the test "
        "for impossible colors names none. A precision of 100% only means that no false alarm "
        "occurred among these pictures.",
        "",
    ]
    for kind in CLASSES:
        part = [row for row in rows if HIDDEN[row["case"]].kind == kind]
        body = []
        for name in (*names, "all"):
            mine = part if name == "all" else [row for row in part if row["category"] == name]
            if not mine:
                continue
            found = rate(mine, alarm)
            named = [row for row in mine if row["places"]]
            body.append(
                [
                    name,
                    str(found),
                    _percent(1 - found.value),
                    _percent(rate([r for r in mine if not r["before"]], _new).value),
                    _percent(rate(named, _right_plane).value),
                    str(false[name]),
                    *_score(found, false[name]),
                ]
            )
        lines += [f"### {kind}", ""]
        head = ["Category", "Recall", "False negatives", "New", "Right plane", "False positives"]
        lines += _table([*head, *SCORE], body)

    lines += ["## Hidden data by case", "", "Recall in each category.", ""]
    by = defaultdict(list)
    for row in rows:
        by[row["case"]].append(row)
    body = []
    for number, case in enumerate(HIDDEN):
        mine = by[number]
        cells = [
            _percent(rate([row for row in mine if row["category"] == name], alarm).value)
            for name in names
        ]
        body.append([case.kind, case.name, str(rate(mine, alarm)), *cells])
    lines += _table(["Class", "Hidden data", "All categories", *names], body)

    repeated = [row for row in rows if HIDDEN[row["case"]].text]
    lines += [
        "Nothing in the application says that data repeats. Alarms above come from the tests for "
        "replaced bits and for data in order.",
        "",
    ]
    for start in dict.fromkeys(HIDDEN[row["case"]].placement for row in repeated):
        mine = [row for row in repeated if HIDDEN[row["case"]].placement == start]
        found = rate(mine, lambda row: row["found"])
        lines.append(f"Repeated text, {start}: read in {found}.")
    return [*lines, ""]


def _text_tables(rows: list[Row], wrong: Rate, false: dict[str, Rate]) -> list[str]:
    def found(keep: Callable[[str, int, str], bool]) -> Rate:
        return rate([row for row in rows if keep(*TEXTS[row["text"]])], lambda row: row["found"])

    lines = ["## Text at different positions", ""]
    lines += [
        "Found means that the search reports at least half of the hidden text in one piece. Whole "
        "means that every character was read. Compressed bytes are left out of the first table.",
        "",
    ]
    readable = [row for row in rows if TEXTS[row["text"]][0] not in UNREADABLE]
    body = []
    for position in POSITIONS:
        mine = [row for row in readable if TEXTS[row["text"]][2] == position]
        if not mine:
            continue
        recall = rate(mine, lambda row: row["found"])
        whole = rate(mine, lambda row: row["whole"])
        body.append(
            [position, str(recall), _percent(1 - recall.value), _percent(whole.value), str(wrong)]
            + _score(recall, wrong)
        )
    head = ["Position", "Recall", "False negatives", "Whole", "False positives", *SCORE]
    lines += _table(head, body)

    for title, axis, values in (
        ("length", 1, TEXT_LENGTHS),
        ("kind", 0, TEXT_KINDS),
    ):
        lines += [f"### Recall by position and {title}", ""]
        body = [
            [position]
            + [
                _percent(
                    found(
                        lambda *case, p=position, v=value, a=axis: (
                            case[2] == p and case[a] == v and (a == 0 or case[0] not in UNREADABLE)
                        )
                    ).value
                )
                for value in values
            ]
            for position in POSITIONS
        ]
        lines += _table(["Position", *(f"{value}" for value in values)], body)

    lines += ["### By category, from the first pixel", ""]
    body = []
    for name in dict.fromkeys(row["category"] for row in readable):
        mine = [
            row
            for row in readable
            if row["category"] == name and TEXTS[row["text"]][2] == POSITIONS[0]
        ]
        if mine:
            body.append([name, str(rate(mine, lambda row: row["found"])), str(false[name])])
    lines += _table(["Category", "Recall", "False positives"], body)

    tested = [row for row in rows if "levels" in row]
    lines += [
        f"The pixel tests raise a new alarm for {rate(tested, _new)} of the texts with "
        f"{TEXT_LENGTHS[-1]:,} characters.",
        "",
    ]
    return lines


def render(header: dict, rows: list[Row]) -> str:
    files = [row for row in rows if row["category"] == PALETTE_FILES]
    rows = [row for row in rows if row["category"] != PALETTE_FILES]
    written = [row for row in rows if "text" in row]
    clean = [row for row in rows if "text" not in row and row["case"] is None]
    hidden = [row for row in rows if "text" not in row and row["case"] is not None]
    names = [view.name for view in CATEGORIES if any(r["category"] == view.name for r in clean)]
    false = {name: rate([r for r in clean if r["category"] == name], alarm) for name in names}
    false["all"] = rate(clean, alarm)
    false_text = {
        name: rate(
            [row for row in clean if row["category"] == name], lambda r: "text" in r["reported"]
        )
        for name in names
    }
    large = [row for row in clean if row["pixels"] > 300_000]
    lines = [
        f"STEGOMINE {header['version']}, commit {header['commit']}, {header['set']} set. "
        f"{len(clean):,} unchanged pictures, {len(hidden):,} with hidden data and "
        f"{len(written):,} with a text. Ranges are 95% confidence intervals.",
        "",
        *_clean_tables(clean, files, names),
    ]
    if hidden:
        lines += _class_tables(hidden, false, names)
    if written:
        wrong = rate(clean, lambda row: "text" in row["reported"])
        lines += _text_tables(written, wrong, false_text)
    if large:
        per = [
            _median(row[key] / row["pixels"] * 1e6 for row in large)
            for key in ("seconds", "search_seconds")
        ]
        lines += [
            f"Time per megapixel with all processors in use: pixel tests {per[0]:.2f} s, "
            f"search for readable data {per[1]:.2f} s (middle value).",
            "",
        ]
    return "\n".join(lines)

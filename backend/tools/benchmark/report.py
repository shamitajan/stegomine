"""Tables in Markdown from saved results."""

from __future__ import annotations

from collections.abc import Iterator

from .cases import CASES
from .metrics import Rate, Row, alarm, f1, judged, precision, rate
from .run import VIEWS


def _table(head: list[str], rows: list[list[str]]) -> Iterator[str]:
    yield "| " + " | ".join(head) + " |"
    yield "|" + " --- |" * len(head)
    for row in rows:
        yield "| " + " | ".join(row) + " |"
    yield ""


def _percent(value: float | None) -> str:
    return "none" if value is None else f"{value:.1%}"


def render(header: dict, rows: list[Row]) -> str:
    tests = list(rows[0]["levels"])
    groups = list(dict.fromkeys(row["group"] for row in rows))
    order = [view.name for view in VIEWS] + ["generated"]
    groups.sort(key=order.index)
    clean = [row for row in rows if row["case"] is None]
    altered = [row for row in rows if row["case"] is not None]
    lines = [
        f"STEGOMINE {header['version']}, {header['set']} set. {len(clean):,} unchanged and "
        f"{len(altered):,} altered images. Ranges are 95% confidence intervals.",
        "",
        "## False alarms on unchanged images",
        "",
    ]
    false: dict[str, Rate] = {}
    body = []
    for group in groups:
        members = [row for row in clean if row["group"] == group]
        false[group] = rate(members, alarm)
        cells = [str(rate(members, lambda row, test=test: alarm(row, test))) for test in tests]
        body.append([group, str(false[group]), *cells])
    lines += _table(["Group", "Any test", *tests], body)

    lines += ["## Images with a result", ""]
    body = [
        [group]
        + [
            str(rate([r for r in clean if r["group"] == group], lambda r, t=test: judged(r, t)))
            for test in tests
        ]
        for group in groups
    ]
    lines += _table(["Group", *tests], body)

    tested = [group for group in groups if any(row["group"] == group for row in altered)]
    lines += ["## Found, by case", ""]
    body = []
    by_case: dict[tuple[str, str], list[Row]] = {}
    for row in altered:
        by_case.setdefault((row["case"], row["group"]), []).append(row)
    for case in dict.fromkeys(row["case"] for row in altered):
        cells = [case]
        for group in tested:
            found = rate(by_case.get((case, group), []), alarm)
            cells.append(_percent(found.value))
        everything = [row for group in tested for row in by_case.get((case, group), [])]
        cells += [_percent(rate(everything, lambda r, t=t: alarm(r, t)).value) for t in tests]
        body.append(cells)
    lines += _table(["Hidden data", *tested, *(f"{test}, all groups" for test in tests)], body)

    matching = {case.name for case in CASES if case.matching}
    lines += [
        "## By group: recall, false negatives, false positives and precision",
        "",
        "All cases of a kind count equally. Precision assumes that half of all images hold data.",
        "",
    ]
    body = []
    for kind, wanted in (("LSB matching", True), ("Replaced bits", False)):
        for group in tested:
            found = rate(
                [r for r in altered if r["group"] == group and (r["case"] in matching) == wanted],
                alarm,
            )
            if found.total:
                right = precision(found.value, false[group].value, 0.5)
                missed = Rate(found.total - found.count, found.total)
                cells = [_percent(right), _percent(f1(right, found.value))]
                body.append([kind, group, str(found), str(missed), str(false[group]), *cells])
    head = ["Hidden data", "Group", "Recall", "False negatives", "False positives"]
    lines += _table([*head, "Precision", "F1"], body)

    lines += ["## Precision and F1, all cases together", ""]
    body = []
    for name, test in (("Any test", None), *((test, test) for test in tests)):
        found = rate(altered, lambda row, test=test: alarm(row, test))
        wrong = rate(
            [row for row in clean if row["group"] in tested], lambda row, t=test: alarm(row, t)
        )
        cells = [name, str(found), str(wrong)]
        for common in (0.5, 0.01):
            right = precision(found.value, wrong.value, common)
            cells += [_percent(right), _percent(f1(right, found.value))]
        body.append(cells)
    head = ["Test", "Recall", "False alarms"]
    head += [
        f"{name}, {share}"
        for share in ("half hold data", "1% hold data")
        for name in ("Precision", "F1")
    ]
    lines += _table(head, body)

    speed = sorted(row["seconds"] / row["pixels"] * 1e6 for row in rows if row["pixels"] > 60_000)
    lines += [
        f"Time per megapixel: middle {speed[len(speed) // 2]:.2f} s, "
        f"95% are below {speed[int(len(speed) * 0.95)]:.2f} s, with all processors in use.",
        "",
    ]
    return "\n".join(lines)

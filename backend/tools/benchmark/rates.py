"""Write the rates of ordinary images that STEGOMINE shows beside its findings."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from pprint import pformat
from typing import Any

from stegomine.analysis import rates

from .metrics import Row
from .run import read

PATH = Path(rates.__file__)
SMALL = "small PNG files"
HEADER = '''"""How often ordinary images reach each result.

Made by `python -m tools.benchmark rates`.

groups: images of each kind. tests: images with this result, by test, result and kind.
any: images with an alarm in any test. alarms: images in which no, one, two or more tests did so.
readable: false finds of readable data, with small PNG files such as icons counted separately.
"""

RATES = '''


def rates(tests: Path, texts: Path) -> dict[str, Any]:
    head, rows = read(tests)
    clean: list[Row] = [
        row for row in rows if row["case"] is None and row["group"] not in ("generated", SMALL)
    ]
    groups = Counter(row["group"] for row in clean)
    counted = Counter(
        (test, level, row["group"]) for row in clean for test, level in row["levels"].items()
    )
    names = sorted({test for test, _, _ in counted})
    alarms = Counter(list(row["levels"].values()).count("anomaly") for row in clean)
    _, found = read(texts)
    plain = [row for row in found if row["case"] is None]
    small = [row for row in plain if row["group"] == SMALL]
    others = [row for row in plain if row["group"] != SMALL]
    return {
        "set": head["set"],
        "version": head["version"],
        "groups": dict(groups),
        "tests": {
            test: {
                level: {group: counted[test, level, group] for group in groups}
                for level in ("anomaly", "mixed")
            }
            for test in names
        },
        "any": {
            group: sum(
                "anomaly" in row["levels"].values() for row in clean if row["group"] == group
            )
            for group in groups
        },
        "alarms": [alarms[count] for count in range(len(names) + 1)],
        "readable": {
            "images": len(others),
            "found": sum(bool(row["text"] or row["other"]) for row in others),
            "small_files": len(small),
            "found_in_small_files": sum(bool(row["text"] or row["other"]) for row in small),
        },
    }


def write(tests: Path, texts: Path) -> None:
    PATH.write_text(
        HEADER + pformat(rates(tests, texts), width=98, sort_dicts=False) + "\n", encoding="utf-8"
    )

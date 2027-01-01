"""Rates with their uncertainty. `None` marks a figure that cannot be calculated."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from math import sqrt
from typing import Any

Row = dict[str, Any]


@dataclass(frozen=True)
class Rate:
    count: int
    total: int

    @property
    def value(self) -> float | None:
        return self.count / self.total if self.total else None

    @property
    def interval(self) -> tuple[float, float] | None:
        """95% confidence interval by Wilson's method, which also suits rates near 0 and 1."""
        if not self.total:
            return None
        z = 1.959964
        share, size = self.count / self.total, self.total
        middle = (share + z * z / (2 * size)) / (1 + z * z / size)
        reach = z / (1 + z * z / size) * sqrt(share * (1 - share) / size + (z / (2 * size)) ** 2)
        return max(0.0, middle - reach), min(1.0, middle + reach)

    def __str__(self) -> str:
        if not self.total:
            return "none tested"
        low, high = self.interval
        return f"{self.value:.1%} ({low:.1%} to {high:.1%}), {self.count} of {self.total}"


def rate(rows: Iterable[Row], hit: Callable[[Row], bool]) -> Rate:
    results = [hit(row) for row in rows]
    return Rate(sum(results), len(results))


def precision(found: float, false_alarms: float, common: float) -> float | None:
    """Share of alarms that are right when `common` of all images hold hidden data."""
    right, wrong = found * common, false_alarms * (1 - common)
    return right / (right + wrong) if right + wrong else None


def f1(precision: float | None, recall: float) -> float | None:
    if not precision or not recall:
        return None if precision is None else 0.0
    return 2 * precision * recall / (precision + recall)


def alarm(row: Row, test: str | None = None) -> bool:
    """True when this test, or any test, reports an anomaly. Mixed signals never count."""
    levels = row["levels"]
    return "anomaly" in (levels.values() if test is None else (levels.get(test),))


def judged(row: Row, test: str) -> bool:
    return row["levels"].get(test) != "no_result"

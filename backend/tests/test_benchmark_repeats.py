"""The benchmark for repeated data: what it hides, how it judges finds, and its tables."""

import numpy as np
import pytest
from conftest import photo

from tools.benchmark import catalog, repeats
from tools.benchmark.repeats import APART, CASES, EVEN, GROUPS, NATURAL, hide_repeated, natural
from tools.benchmark.repeats_report import DETAILS, render, right

SHA = "ab" * 32


def _block(case):
    return np.random.default_rng(case.size).bytes(case.size)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_each_case_changes_only_its_bits_and_says_where(case):
    before = photo(900, 700)
    block = _block(case)
    after, spans = hide_repeated(before, case, SHA, block)
    assert np.array_equal(after, hide_repeated(before, case, SHA, block)[0])
    assert len(spans) == {APART: case.copies, EVEN: case.copies, GROUPS: 2}.get(case.spread, 1)
    if case.way == "LSB matching":
        assert np.abs(after.astype(int) - before).max() == 1
    else:
        allowed = np.uint8(sum(1 << plane for plane in case.planes))
        assert not ((before ^ after) & ~allowed).any()
    others = ["RGB".index(name) for name in "RGB" if name not in case.channels]
    assert np.array_equal(before[:, :, others], after[:, :, others])
    changed = (before != after).any(2)
    changed = (changed.T if case.way == "columns" else changed).reshape(-1)
    inside = np.zeros(len(changed), bool)
    for start, end in spans:
        inside[start : end + 1] = True
    assert changed.any() and not changed[~inside].any()


def test_the_copies_are_equal():
    case = next(case for case in CASES if case.spread == APART and case.copies == 4)
    block = _block(case)
    after, spans = hide_repeated(photo(900, 700), case, SHA, block)
    bits = np.unpackbits(np.frombuffer(block, np.uint8))
    for start, _ in spans:
        values = after.reshape(-1)[start * 3 : start * 3 + len(bits) + 3] & 1
        assert any(np.array_equal(values[skip:][: len(bits)], bits) for skip in range(3))


def test_what_does_not_fit_is_left_out():
    case = next(case for case in CASES if case.size == 8000)
    assert hide_repeated(photo(64, 64), case, SHA, _block(case)) is None


@pytest.mark.parametrize("kind", NATURAL)
def test_pictures_that_repeat_by_nature(kind):
    picture = photo(400, 300)
    made = natural(picture, kind, SHA)
    assert made.dtype == np.uint8 and made.shape[2] == 3
    assert np.array_equal(made, natural(picture, kind, SHA))


def test_every_case_uses_its_number_of_pictures(monkeypatch, tmp_path):
    items = [
        catalog.Item("tuning-4", group, 0, f"{group}{number}", f"{group}{number}")
        for group in catalog.GROUPS
        for number in range(40)
    ]
    monkeypatch.setattr(catalog, "catalog", lambda: ([], items))
    jobs = repeats.jobs(tmp_path, ["tuning-4"], 3, 0, False, None)
    for slot, count in ((4, len(CASES)), (6, len(NATURAL))):
        used = [number for job in jobs for number in job[slot]]
        assert {used.count(number) for number in range(count)} == {3 * len(repeats.VIEWS)}


def _row(**more):
    return {"category": "screenshots", "finds": [], "seconds": 0.1, "levels": {}, **more}


def test_a_find_must_be_at_the_right_place():
    number = next(n for n, case in enumerate(CASES) if case.copies == 4 and case.size == 500)
    find = {
        "channels": "RGB",
        "planes": [0],
        "order": "rows",
        "bits": 4000,
        "copies": 4.0,
        "parts": 1,
        "spans": [[1000, 6333]],
        "evidence": 500.0,
        "content": "unknown",
    }
    truth = {"kind": "hidden", "case": number, "bits": 4000, "spans": [[1000, 6333]]}
    row = _row(**truth, finds=[find])
    assert right(row) == find
    assert all(check(row, find) for _, check in DETAILS)
    assert right(_row(**truth, finds=[{**find, "spans": [[20000, 25333]]}])) is None
    assert right(_row(**truth, finds=[{**find, "planes": [3]}])) is None
    header = {"version": "1", "commit": "c", "set": "s", "limit": None, "pixel_tests": True}
    rows = [_row(kind="clean"), _row(kind="once"), _row(kind="natural", natural=NATURAL[0]), row]
    text = render(header, rows)
    assert "100.0% (20.7% to 100.0%), 1 of 1" in text
    assert "0.0% (0.0% to 79.3%), 0 of 1" in text

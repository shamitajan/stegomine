"""The separate payload classes, the audit of the sets and their tables."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest
from conftest import photo, png_bytes
from PIL import Image

from tools.benchmark import audit, catalog, color16, evaluate, performance, run
from tools.benchmark.evaluate import HIDDEN, LATTICE, PIECES, PLACES, POSITIONS, hide_data
from tools.benchmark.evaluate_report import render
from tools.benchmark.searches_report import compare

SHA = "ab" * 32


@pytest.mark.parametrize("case", HIDDEN, ids=lambda case: f"{case.kind}: {case.name}")
def test_each_case_changes_only_what_it_says(case):
    before = photo(240, 160)
    after = hide_data(before, case, SHA)
    assert np.array_equal(after, hide_data(before, case, SHA))
    assert not np.array_equal(after, hide_data(before, case, "cd" * 32))
    others = ["RGB".index(name) for name in "RGB" if name not in case.channels]
    assert np.array_equal(before[:, :, others], after[:, :, others])
    share = case.share / 2
    if case.kind == "LSB matching":
        assert np.abs(after.astype(int) - before).max() == 1
        assert (before != after).mean() == pytest.approx(share, abs=0.02)
        return
    changed = before ^ after
    assert not (changed & ~np.uint8(sum(1 << plane for plane in case.planes))).any()
    mine = ["RGB".index(name) for name in case.channels]
    for plane in case.planes:
        found = (changed[:, :, mine] >> plane & 1).mean()
        # A short block has as many ones as chance gave it.
        assert found == pytest.approx(share, abs=0.10 * case.share if case.block else 0.02)


@pytest.mark.parametrize("size", [(327, 245), (301, 777), (1920, 1080)])
def test_a_resized_picture_stays_within_the_limit_of_the_application(tmp_path, size):
    Image.new("RGB", size).save(tmp_path / "a.png")
    width, height = performance._sized(tmp_path / "a.png", performance.SIZES[-1]).size
    assert 23_900_000 < width * height <= 24_000_000


def test_names_are_unique_and_classes_are_separate():
    assert len({(case.kind, case.name) for case in HIDDEN}) == len(HIDDEN)
    assert evaluate.CLASSES == ("in order", "scattered", "repeated", "LSB matching")
    assert len(set(evaluate.TEXTS)) == len(evaluate.TEXTS)


def _case(placement, share, **more):
    return next(
        case
        for case in HIDDEN
        if (case.placement, case.share, case.planes, case.channels)
        == (placement, share, (0,), "RGB")
        and case.block == more.get("block", 0)
        and not case.text
    )


def _touched(placement, share, **more):
    before = np.zeros((160, 240, 3), np.uint8)
    return np.flatnonzero(hide_data(before, _case(placement, share, **more), SHA).reshape(-1) & 1)


def test_scattered_places_differ_in_their_order():
    size = 240 * 160 * 3
    lattice, chance = (_touched(name, 0.10) for name in (LATTICE, PLACES))
    # A lattice fills single pixels at about equal distances. Pure chance leaves any gap.
    short = [np.isin(np.diff(places), range(4, 28)).mean() for places in (lattice, chance)]
    assert short[0] < 0.01 and short[1] > 0.4
    assert chance[0] < size * 0.01 and chance[-1] > size * 0.99
    pieces = _touched(PIECES, 0.10)
    gaps = np.diff(pieces)
    assert (gaps > 60).sum() <= 7 and len(pieces) == pytest.approx(size * 0.05, rel=0.1)


def test_a_repeated_block_comes_back_at_its_distance():
    before = np.zeros((160, 240, 3), np.uint8)
    bits = hide_data(before, _case("in order", 0.30, block=500), SHA).reshape(-1) & 1
    used = bits[: int(before.size * 0.30) // 8 * 8]
    assert np.array_equal(used[4000:], used[:-4000])
    assert not bits[len(used) :].any()
    text = next(case for case in HIDDEN if case.text and case.placement == "in order")
    block = (b"Meet at the north gate at nine. " * 20)[:500]
    bits = hide_data(before, text, SHA, block).reshape(-1) & 1
    assert np.packbits(bits[:8000]).tobytes() == block * 2


@pytest.mark.parametrize("position", POSITIONS)
def test_texts_can_be_read_back_where_they_were_written(position):
    data = b"Meet at the north gate at nine."
    before = photo(96, 64)
    after = evaluate.hide_text(before, data, position, np.random.default_rng(5))
    changed = np.flatnonzero((before ^ after).reshape(-1))
    assert 0 < len(changed) <= len(data) * 8
    channels = {"red": [0], "green": [1], "blue": [2, 1, 0]}.get(position.split()[0], [0, 1, 2])
    flat = after[:, :, channels]
    if position.startswith("columns"):
        flat = flat.transpose(1, 0, 2)
    flat = flat.reshape(-1)[:: 5 if position == "every 5th value" else 1]
    planes = {"plane 2": [2], "planes": [1, 0], "plane 5": [5], "green": [1]}
    planes = next((found for name, found in planes.items() if position.startswith(name)), [0])
    bits = np.stack([flat >> plane & 1 for plane in planes], 1).reshape(-1)
    order = "little" if position.startswith("lowest") else "big"
    starts = [
        shift for shift in range(8) if data in np.packbits(bits[shift:], bitorder=order).tobytes()
    ]
    if position == "scattered":
        assert starts == []
    elif position.endswith("random bit"):
        assert starts and starts[0] > 0
    elif position == "up to the last pixel":
        assert np.packbits(bits[-len(data) * 8 :]).tobytes() == data
    else:
        assert 0 in starts
        begins = np.packbits(bits).tobytes().startswith(data)
        assert begins == (position in ("first pixel", "every 5th value"))
    assert evaluate.hide_text(before[:6, :8], data, position, np.random.default_rng(5)) is None


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """Four pictures and a text of a new set, and one older picture, without a network."""
    rows, texts = [], []
    for name in ("images", "texts"):
        (tmp_path / name).mkdir()

    def add(chosen, group, data):
        name = hashlib.sha256(data).hexdigest()
        (tmp_path / "images" / name).write_bytes(data)
        rows.append([chosen, group, 0, f"{chosen} {group}", name])

    for number, group in enumerate(("small", "screenshots", "palette")):
        add("validation-4", group, png_bytes(photo(200, 150, number)))
    add("tuning", "small", png_bytes(255 - photo(200, 150, 9)))
    prose = (
        "Meet me at the north gate at nine.\nBring the letter with you, please.\n" * 60
    ).encode()
    name = hashlib.sha256(prose).hexdigest()
    (tmp_path / "texts" / name).write_bytes(prose)
    texts.append(["validation-4", "prose", 0, "a.txt", name])
    sources = [{"url": "https://example.invalid/a.zip", "sha256": "0" * 64, "bytes": 1}]
    for name, kind, items in (("LIST", "images", rows), ("TEXTS", "texts", texts)):
        path = tmp_path / f"{kind}.json"
        path.write_text(json.dumps({"sources": sources, kind: items}))
        monkeypatch.setattr(catalog, name, path)
    monkeypatch.setattr(evaluate, "ProcessPoolExecutor", ThreadPoolExecutor)
    monkeypatch.setattr(audit, "ProcessPoolExecutor", ThreadPoolExecutor)
    return tmp_path


def test_a_run_repeats_and_gives_tables(folder, monkeypatch):
    chosen = tuple(next(case for case in HIDDEN if case.kind == kind) for kind in evaluate.CLASSES)
    monkeypatch.setattr(evaluate, "HIDDEN", chosen)
    monkeypatch.setattr("tools.benchmark.evaluate_report.HIDDEN", chosen)
    written = (("prose", 40, "first pixel"), ("prose", 1000, "random bit"))
    monkeypatch.setattr(evaluate, "TEXTS", written)
    monkeypatch.setattr("tools.benchmark.evaluate_report.TEXTS", written)
    results = []
    for name in ("first", "second"):
        evaluate.run(folder, "validation-4", 1, 2, folder / name, 1)
        header, rows = run.read(folder / name)
        for row in rows:
            row.pop("seconds", None)
            row.pop("search_seconds", None)
            row.pop("elsewhere_seconds", None)
        results.append(rows)
    assert results[0] == results[1]
    assert header["images.json"] == hashlib.sha256(catalog.LIST.read_bytes()).hexdigest()
    rows = run.read(folder / "first")[1]
    # Seven views of the small picture, one of each other one, and one file with its color table.
    assert sum("text" not in row and row["case"] is None for row in rows) == 7 + 1 + 1 + 1
    first = [row for row in rows if row.get("text") == 0]
    assert len(first) == 2 and all(row["found"] and row["whole"] for row in first)
    table = render(header, rows)
    for part in ("### repeated", "## Text at different positions", "palette files, as stored"):
        assert part in table


def test_two_versions_are_compared_by_the_same_rule(folder, monkeypatch):
    chosen = tuple(case for case in HIDDEN if case.text or case.name.startswith("RGB plane 0, 8"))
    for place in ("evaluate", "evaluate_report", "searches_report"):
        monkeypatch.setattr(f"tools.benchmark.{place}.HIDDEN", chosen)
        written = (("prose", 200, "first pixel"), ("prose", 200, "random bit"))
        monkeypatch.setattr(f"tools.benchmark.{place}.TEXTS", written)
    evaluate.run(folder, "validation-4", 1, 2, folder / "new", 1, False)
    monkeypatch.setattr(evaluate, "search_text", None)
    evaluate.run(folder, "validation-4", 1, 2, folder / "old", 1, False)
    old, new = (run.read(folder / name) for name in ("old", "new"))
    assert not any("levels" in row for row in new[1])
    found = {
        name: [r["found"] for r in rows[1] if r.get("text") == 1]
        for name, rows in (("old", old), ("new", new))
    }
    assert found == {"old": [False, False], "new": [True, True]}
    assert all(row["found"] and not row["wrong"] for row in new[1] if "text" in row)
    table = compare(old, new)
    assert "are not found now: 0." in table and "gives another result: 0 of" in table
    with pytest.raises(SystemExit):
        compare(old, (new[0], new[1][:-1]))


def test_a_report_of_something_else_is_wrong():
    data = b"Meet at the north gate at nine."
    assert evaluate._holds(b"x" + data[4:25], data, 16)
    assert not evaluate._holds(data[:15], data, 16)
    assert not evaluate._holds(b"Another text", data, evaluate.PIECE)


def test_every_case_uses_its_number_of_pictures(monkeypatch, tmp_path):
    items = [
        catalog.Item("validation-4", group, 0, f"{group}{number}", f"{group}{number}")
        for group in catalog.GROUPS
        for number in range(40)
    ]
    monkeypatch.setattr(catalog, "catalog", lambda: ([], items))
    jobs = evaluate.jobs(tmp_path, "validation-4", 5, 20)
    cases = [number for job in jobs for number in job[4]]
    assert {cases.count(number) for number in range(len(HIDDEN))} == {5 * len(evaluate.CATEGORIES)}
    texts = [number for job in jobs for number, _ in job[5]]
    assert {texts.count(number) for number in range(len(evaluate.TEXTS))} == {20}
    assert max(len(job[4]) for job in jobs) <= 54 * 5 // 40 + 1


def test_the_audit_finds_copies_changes_and_shared_lines(folder):
    clean = audit.audit(folder, ["validation-4"], 1)
    assert "4 of 4 pictures were read, 0 do not match" in clean
    assert "in different sets that look alike: 0." in clean
    assert "share more than 2% of their lines with another set: 0." in clean

    data = json.loads(catalog.LIST.read_text())
    # A brighter copy of a new picture, with another hash, in an older set.
    copy = png_bytes(np.clip(photo(200, 150, 0).astype(int) + 3, 0, 255).astype(np.uint8))
    name = hashlib.sha256(copy).hexdigest()
    (folder / "images" / name).write_bytes(copy)
    data["images"].append(["tuning", "small", 0, "copy", name])
    catalog.LIST.write_text(json.dumps(data))
    data = json.loads(catalog.TEXTS.read_text())
    prose = (folder / "texts" / data["texts"][0][4]).read_bytes() + b"One more line.\n"
    name = hashlib.sha256(prose).hexdigest()
    (folder / "texts" / name).write_bytes(prose)
    data["texts"].append(["tuning", "prose", 0, "b.txt", name])
    catalog.TEXTS.write_text(json.dumps(data))
    found = audit.audit(folder, ["validation-4"], 1)
    assert "- tuning and validation-4: " in found
    assert "with another set: 1." in found


@pytest.mark.parametrize("name", [name for name in color16.VARIANTS if name.startswith("5-6-5")])
def test_reduced_colors_have_a_fixed_pattern_that_hidden_data_breaks(name):
    bits, way = color16.VARIANTS[name]
    reduced = color16.reduce(photo(240, 160), bits, way)
    assert [len(np.unique(reduced[:, :, c])) <= 1 << bits[c] for c in range(3)] == [True] * 3
    assert color16.fitting(reduced) == 1
    assert color16.fitting(photo(240, 160)) < 0.1
    assert color16.fitting(hide_data(reduced, HIDDEN[0], SHA)) < 1

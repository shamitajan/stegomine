"""The measuring tool itself must be right, or its rates mean nothing."""

import hashlib
import io
import json
import re
import tarfile

import numpy as np
import pytest
from conftest import photo, png_bytes

from tools.benchmark import catalog, metrics, report, run
from tools.benchmark.cases import CASES, Case, hide, load

SHA = "ab" * 32


def test_the_image_list_is_complete_and_keeps_its_sets_apart():
    sources, items = catalog.catalog()
    assert len({item.sha256 for item in items}) == len(items)
    assert {item.set for item in items} == set(catalog.SETS)
    assert {item.group for item in items} == {"small", "large", "artwork"}
    for source in sources:
        assert source.url.startswith("https://")
        assert re.fullmatch(r"[0-9a-f]{64}", source.sha256)
    for item in items:
        assert re.fullmatch(r"[0-9a-f]{64}", item.sha256)
        assert 0 <= item.source < len(sources)


@pytest.mark.parametrize(
    "case", [case for case in CASES if case.placement != "LSB matching"], ids=lambda c: c.name
)
def test_hidden_data_stays_in_its_planes_channels_and_size(case):
    before = photo(96, 64)
    after = hide(before, case, SHA)
    changed = before ^ after
    allowed = sum(1 << plane for plane in case.planes)
    assert not (changed & ~np.uint8(allowed)).any()
    for index, name in enumerate("RGB"):
        # Half of the replaced bits already had the right value.
        expected = case.share / 2 if name in case.channels else 0
        for plane in case.planes:
            share = (changed[:, :, index] >> plane & 1).mean()
            assert share == pytest.approx(expected, abs=0.03)
    assert np.array_equal(after, hide(before, case, SHA))


def test_placements():
    before = photo(96, 64)

    def rows(placement, sha256=SHA):
        after = hide(before, Case("RGB", (0,), placement, 0.25), sha256)
        return np.flatnonzero((before != after).any(axis=(1, 2)))

    assert rows("in order")[-1] <= 16
    assert len(rows("scattered")) == 64
    found = [rows("in order, random start", f"{number:064x}"[::-1]) for number in range(1, 9)]
    assert all(item[-1] - item[0] <= 17 for item in found)
    assert len({item[0] for item in found}) > 4


def test_matching_moves_values_by_one():
    before = photo(96, 64)
    before[:4] = 0
    before[4:8] = 255
    moved = hide(before, Case("RGB", (0,), "LSB matching", 1.0), SHA).astype(int) - before
    assert set(np.unique(moved)) == {-1, 0, 1}
    assert (moved != 0).mean() == pytest.approx(0.5, abs=0.02)


def test_cutting_keeps_pixel_values():
    pixels = photo(200, 120)
    assert np.array_equal(load(png_bytes(pixels), pixels=10**6), pixels)
    part = load(png_bytes(pixels), pixels=6_000)
    assert part.shape == (60, 100, 3)
    assert np.array_equal(part, pixels[16:76, 48:148])


def test_wilson_interval_and_rates():
    # Published example: 81 of 263 gives 0.2553 to 0.3662.
    low, high = metrics.Rate(81, 263).interval
    assert (low, high) == (pytest.approx(0.2553, abs=1e-4), pytest.approx(0.3662, abs=1e-4))
    assert metrics.Rate(0, 20).interval[0] == 0
    assert metrics.Rate(0, 0).value is None
    right = metrics.precision(0.95, 0.05, 0.01)
    assert right == pytest.approx(0.0095 / (0.0095 + 0.0495))
    assert metrics.f1(0.5, 1.0) == pytest.approx(2 / 3)
    assert metrics.precision(0, 0, 0.5) is None
    assert metrics.f1(None, 0.0) is None


def test_mixed_signals_are_not_counted_as_found():
    row = {"levels": {"a": "mixed", "b": "no_result"}}
    assert not metrics.alarm(row)
    assert not metrics.judged(row, "b")
    assert metrics.alarm({"levels": {"a": "mixed", "b": "anomaly"}})
    assert not metrics.alarm({"levels": {"a": "mixed", "b": "anomaly"}}, "a")


def small_catalog(tmp_path, monkeypatch, content):
    """Two images in a tar file, served from the archive folder without a network."""
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz") as archive:
        for name, data in (("../../escape.png", content[0]), ("b.png", content[1])):
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))
    (tmp_path / "archives").mkdir()
    (tmp_path / "archives" / "set.tgz").write_bytes(packed.getvalue())
    hashes = [hashlib.sha256(data).hexdigest() for data in content]
    source = {"url": "https://example.invalid/set.tgz", "sha256": "0" * 64, "bytes": 1}
    images = [
        ["tuning", "small", 0, "../../escape.png", hashes[0]],
        ["tuning", "large", 0, "b.png", hashes[1]],
    ]
    path = tmp_path / "images.json"
    path.write_text(json.dumps({"sources": [source], "images": images}))
    monkeypatch.setattr(catalog, "LIST", path)
    return hashes


def test_fetching_checks_files_and_never_uses_their_paths(tmp_path, monkeypatch):
    content = [png_bytes(photo(40, 30, seed)) for seed in (1, 2)]
    hashes = small_catalog(tmp_path, monkeypatch, content)
    catalog.fetch(tmp_path)
    assert {path.name for path in (tmp_path / "images").iterdir()} == set(hashes)
    assert not (tmp_path.parent.parent / "escape.png").exists()
    _, items = catalog.catalog()
    assert catalog.read(tmp_path, items[0]) == content[0]
    (tmp_path / "images" / hashes[0]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        catalog.read(tmp_path, items[0])


def test_a_listed_file_with_other_content_is_refused(tmp_path, monkeypatch):
    small_catalog(tmp_path, monkeypatch, [b"one", b"two"])
    data = json.loads(catalog.LIST.read_text())
    data["images"][1][4] = "f" * 64
    catalog.LIST.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="does not match"):
        catalog.fetch(tmp_path)


def test_two_runs_give_the_same_rates(tmp_path, monkeypatch):
    content = [png_bytes(photo(120, 90, seed)) for seed in (1, 2)]
    small_catalog(tmp_path, monkeypatch, content)
    catalog.fetch(tmp_path)
    monkeypatch.setattr(run, "CASES", CASES[:3])
    monkeypatch.setattr(run, "generated", lambda: {"flat": np.zeros((20, 20, 3), np.uint8)})
    results = []
    for name in ("first", "second"):
        run.run(tmp_path, "tuning", 1, tmp_path / name, 1)
        header, rows = run.read(tmp_path / name)
        for row in rows:
            row.pop("seconds")
        results.append(rows)
        for row in rows:
            row["seconds"] = 0.1
    assert results[0] == results[1]
    # One generated image, one small one, and four views of the large one. The image of the small
    # group and two views of the large one are also measured with each of the three cases.
    assert sum(row["case"] is None for row in results[0]) == 1 + 1 + 4
    assert sum(row["case"] is not None for row in results[0]) == 3 * 3
    results[0][1]["pixels"] = 100_000
    text = report.render(header, results[0])
    assert "small photographs" in text and CASES[0].name in text


def test_layout_search_reads_the_same_pixels_as_the_application(tmp_path):
    from stegomine.analysis.layouts import search
    from stegomine.core.image import load_png
    from tools.benchmark.layouts import as_loaded

    data = np.frombuffer(b"Meet at the north gate at nine.\0", dtype=np.uint8)
    pixels = photo(96, 64)
    flat = pixels.reshape(-1)
    bits = np.unpackbits(data)
    flat[: len(bits)] = flat[: len(bits)] & 254 | bits
    (tmp_path / "a.png").write_bytes(png_bytes(pixels))
    assert search(as_loaded(tmp_path / "a.png")) == search(load_png(png_bytes(pixels)))
    assert len(search(load_png(png_bytes(pixels)))) == 1

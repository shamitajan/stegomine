"""The measuring tool itself must be right, or its rates mean nothing."""

import hashlib
import io
import json
import re
import tarfile
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest
from conftest import photo, png_bytes

from tools.benchmark import catalog, metrics, rates, report, run
from tools.benchmark.cases import CASES, Case, hide, load

SHA = "ab" * 32
ROWS_1_6 = {"images": 24_205, "texts": None}
"""The lists before the sets for repeated data were added."""
IMAGES_1_6_HASH = "aa43eabbce82d1586db217f47a5d8ddfba17ec228faef0b9f319f31957e810a9"
OLD_IMAGES = 13_077
OLD_IMAGES_HASH = "ebf2d62f6a223b4a7eb3f96df12fb20024df9b89c9c00a946df9947ca6a0cfce"
OLD_TEXTS = 2_843
OLD_TEXTS_HASH = "35c97ab0ac415f0a6d179e62db0c365abab15e843e7ea53fa0ea2f5a2a93599a"


def test_the_image_list_is_complete_and_keeps_its_sets_apart():
    sources, items = catalog.catalog()
    assert len({item.sha256 for item in items}) == len(items)
    assert {item.set for item in items} == set(catalog.SETS)
    assert {item.group for item in items} == set(catalog.GROUPS)
    # Textures were added for repeated data, which `run` does not measure.
    assert {view.group for view in run.VIEWS} == set(catalog.GROUPS) - {"textures"}
    for name, groups in (
        ("tuning-4", {"pixel art", "palette", "textures"}),
        ("validation-5", {"textures"}),
        ("validation-6", set(catalog.GROUPS) - {"textures"}),
    ):
        assert {item.group for item in items if item.set == name} == groups
    for name in catalog.SETS[3:9]:
        groups = set(catalog.GROUPS) - {"textures"}
        if not name.endswith("-4"):
            groups -= {"pixel art", "palette"}
        if name.endswith("-2"):
            groups -= {"icons"}
        assert {item.group for item in items if item.set == name} == groups
    assert sum(item.set == "test-3" and item.group != "icons" for item in items) >= 2_000
    assert sum(item.set == "test-3" and item.group == "icons" for item in items) >= 3_000
    for source in sources:
        assert source.url.startswith("https://")
        if not source.single_files:
            assert re.fullmatch(r"[0-9a-f]{64}", source.sha256)
    for item in items:
        assert re.fullmatch(r"[0-9a-f]{64}", item.sha256)
        assert 0 <= item.source < len(sources)


@pytest.mark.parametrize(
    "case", [case for case in CASES if not case.matching], ids=lambda c: c.name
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


def test_matching_in_order_and_in_one_channel():
    before = photo(96, 64)
    after = hide(before, Case("RGB", (0,), "LSB matching, in order", 0.25), SHA)
    changed = (before != after).any(axis=2)
    assert changed[:16].any(axis=1).all() and not changed[16:].any()
    after = hide(before, Case("G", (0,), "LSB matching", 0.5), SHA)
    assert [(before != after)[:, :, index].any() for index in range(3)] == [False, True, False]


def test_old_cases_keep_their_names_and_order():
    # The name decides which data is hidden, and the position decides in which images.
    assert len(CASES) == len({case.name for case in CASES}) == 198
    names = "\n".join(case.name for case in CASES[:162])
    assert hashlib.sha256(names.encode()).hexdigest()[:16] == "504e203f458854f9"


def test_old_entries_of_the_lists_never_change():
    for kind, count, expected in (
        ("images", OLD_IMAGES, OLD_IMAGES_HASH),
        ("texts", OLD_TEXTS, OLD_TEXTS_HASH),
    ):
        _, items = catalog.catalog(kind)
        rows = [f"{i.set} {i.group} {i.source} {i.member} {i.sha256}" for i in items[:count]]
        assert hashlib.sha256("\n".join(rows).encode()).hexdigest() == expected
        assert not any(item.set.endswith("-4") for item in items[:count])
        assert {item.set for item in items[count : ROWS_1_6[kind]]} == {"validation-4", "test-4"}
    _, items = catalog.catalog()
    rows = [f"{i.set} {i.group} {i.source} {i.member} {i.sha256}" for i in items]
    first, last = rows[: ROWS_1_6["images"]], rows[ROWS_1_6["images"] :]
    assert hashlib.sha256("\n".join(first).encode()).hexdigest() == IMAGES_1_6_HASH
    assert {row.split(" ", 1)[0] for row in last} == {"tuning-4", "validation-5", "validation-6"}


def test_sources_of_the_new_sets_are_new_and_serve_one_set():
    sources, items = catalog.catalog()
    used = {}
    for item in items:
        used.setdefault(item.source, set()).add(item.set)
    shared = {
        sources[index].url
        for index, sets in used.items()
        if len(sets) > 1 and sets & {"validation-4", "test-4"}
    }
    # Open Images has a picture for each address, and the codec corpus holds separate collections.
    assert len(shared) == 2
    corpus = next(url for url in shared if "imazen/codec-corpus" in url)
    assert next(iter(shared - {corpus})) == "https://open-images-dataset.s3.amazonaws.com/"
    folders = {
        name: {
            "/".join(item.member.split("/")[:2])
            if item.member.startswith("clic")
            else item.member.split("/")[0]
            for item in items
            if item.set == name and sources[item.source].url == corpus
        }
        for name in ("validation-4", "test-4")
    }
    assert not folders["validation-4"] & folders["test-4"]


@pytest.mark.parametrize(
    "change", ["256 colors", "32 colors, dithered", "web colors", "16-bit color"]
)
def test_views_with_fewer_colors(change):
    pixels = photo(200, 120)
    changed = load(png_bytes(pixels), pixels=10**6, change=change, sha256=SHA)
    assert changed.shape == pixels.shape
    colors = len(np.unique(changed.reshape(-1, 3), axis=0))
    if change == "16-bit color":
        for index, bits in enumerate((5, 6, 5)):
            highest = 2**bits - 1
            kept = np.rint(changed[:, :, index].astype(int) * highest / 255)
            assert np.array_equal(kept, pixels[:, :, index] >> 8 - bits)
    else:
        assert 2 < colors <= {"2": 256, "3": 32, "w": 216}[change[0]]


@pytest.mark.parametrize("change", ["resized", "recolored"])
def test_changed_views(change):
    pixels = photo(200, 120)
    content = png_bytes(pixels)
    changed = load(content, pixels=10**6, change=change, sha256=SHA)
    assert np.array_equal(changed, load(content, pixels=10**6, change=change, sha256=SHA))
    if change == "resized":
        assert not 0.95 < changed.shape[0] / 120 < 1.05
    else:
        assert changed.shape == pixels.shape
        assert (changed != pixels).mean() > 0.5
        assert np.abs(changed.astype(int) - pixels).mean() < 80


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


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*arguments, **options):
        raise AssertionError("a test must not use the network")

    monkeypatch.setattr(catalog.urllib.request, "urlopen", refuse)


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
    monkeypatch.setattr(catalog, "TEXTS", no_texts(tmp_path))
    return hashes


def no_texts(tmp_path):
    path = tmp_path / "no-texts.json"
    path.write_text(json.dumps({"sources": [], "texts": []}))
    return path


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


def test_single_files_are_fetched_from_their_own_address(tmp_path, monkeypatch):
    content = {"a b.png": b"one", "folder/c.png": b"two"}
    asked = []

    def reply(request, timeout):
        url = request.full_url
        asked.append(url)
        return io.BytesIO(
            content[url.removeprefix("https://example.invalid/x/").replace("%20", " ")]
        )

    images = [
        ["test-2", "small", 0, name, hashlib.sha256(data).hexdigest()]
        for name, data in content.items()
    ]
    path = tmp_path / "images.json"
    source = {"url": "https://example.invalid/x/"}
    path.write_text(json.dumps({"sources": [source], "images": images}))
    monkeypatch.setattr(catalog, "LIST", path)
    monkeypatch.setattr(catalog, "TEXTS", no_texts(tmp_path))
    monkeypatch.setattr(catalog.urllib.request, "urlopen", reply)
    catalog.fetch(tmp_path)
    assert sorted(asked)[0] == "https://example.invalid/x/a%20b.png"
    assert [catalog.read(tmp_path, item) for item in catalog.catalog()[1]] == [b"one", b"two"]
    catalog.fetch(tmp_path)
    assert len(asked) == 2

    images[0][4] = "f" * 64
    path.write_text(json.dumps({"sources": [source], "images": images}))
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
    assert "False negatives" in text


def test_new_views_and_more_images_only_for_the_new_sets(tmp_path, monkeypatch):
    items = [
        catalog.Item(name, group, 0, f"{name}{group}{number}", f"{number:064x}")
        for name in ("validation", "validation-2")
        for group in catalog.GROUPS
        for number in range(50)
    ]
    monkeypatch.setattr(catalog, "catalog", lambda: ([], items))
    old, new = (run.jobs(tmp_path, name, 10) for name in ("validation", "validation-2"))
    assert {job[2].name for job in new} - {job[2].name for job in old} == {
        "lossless photographs",
        "resized photographs",
        "recolored photographs",
        "clip art",
        "screenshots",
    }
    number = CASES.index(Case("RGB", (0,), "LSB matching", 0.01))
    for chosen, images in ((old, 10), (new, 40)):
        small = [job for job in chosen if job[2].name == "small photographs"]
        assert sum(number in job[3] for job in small) == images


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


def test_the_text_list_keeps_projects_apart():
    from tools.benchmark import texts

    sources, items = catalog.catalog("texts")
    assert {item.set for item in items} == set(catalog.TEXT_SETS)
    assert len({item.sha256 for item in items}) == len(items)
    generated = {"JSON files", "JSON messages", "compressed bytes", "random bytes"}
    generated |= {"Base64", "hexadecimal"}
    for name in catalog.TEXT_SETS:
        kinds = {item.group for item in items if item.set == name}
        assert kinds == {*(set(texts.KINDS) - generated), "JSON"}
    for source in sources:
        assert source.url.startswith("https://")
        assert re.fullmatch(r"[0-9a-f]{64}", source.sha256)
    # Two collections hold separate files in several sets. Every other project is in one set.
    used = {}
    for item in items:
        used.setdefault(item.source, set()).add(item.set)
    shared = {sources[index].url.rsplit("/", 1)[1] for index, sets in used.items() if len(sets) > 1}
    assert shared == {"webtext.zip", "udhr2.zip"}
    languages = [item for item in items if item.group == "UTF-8"]
    assert len({item.member for item in languages}) == len(languages)


@pytest.fixture
def text_folder(tmp_path, monkeypatch):
    """Eight texts of a few kinds and two pictures, without a network."""
    document = {"user": {"name": "ada", "id": 7}, "items": [{"key": "a1", "port": 8080}] * 3}
    document |= {f"field{number}": number * 1001 for number in range(300)}
    content = {
        "prose": "Meet me at the north gate at nine.\nBring the letter with you, please.\n" * 60,
        "JSON": json.dumps(document, indent=1),
        "UTF-8": "Встреча у северных ворот в девять часов.\n" * 60,
    }
    rows, images = [], []
    for folder in ("texts", "images"):
        (tmp_path / folder).mkdir()
    for kind, text in content.items():
        name = hashlib.sha256(text.encode()).hexdigest()
        (tmp_path / "texts" / name).write_bytes(text.encode())
        rows.append(["tuning", kind, 0, kind, name])
    for number, group in enumerate(("small", "icons")):
        data = png_bytes(photo(200, 150, number))
        name = hashlib.sha256(data).hexdigest()
        (tmp_path / "images" / name).write_bytes(data)
        images.append(["tuning", group, 0, group, name])
    sources = [{"url": "https://example.invalid/a.zip", "sha256": "0" * 64, "bytes": 1}]
    for name, kind, items in (("LIST", "images", images), ("TEXTS", "texts", rows)):
        path = tmp_path / f"{kind}.json"
        path.write_text(json.dumps({"sources": sources, kind: items}))
        monkeypatch.setattr(catalog, name, path)
    return tmp_path


def test_text_samples(text_folder):
    from tools.benchmark import texts

    def sample(kind, length, number=3):
        return texts.excerpt(text_folder, "tuning", kind, length, number)

    for length in (12, 40, 200):
        assert len(sample("prose", length)) == length
        assert sample("prose", length) == sample("prose", 1000)[:length]
        assert len(sample("UTF-8", length).decode()) == length
        assert len(sample("random bytes", length)) == len(sample("hexadecimal", length)) == length
    for number in range(20):
        message = sample("JSON messages", 40, number)
        assert 28 <= len(message) <= 40
        assert json.loads(message)
    assert sample("prose", 40, 1) == sample("prose", 40, 1)
    assert len({sample("random bytes", 40, number) for number in range(9)}) == 9


def test_written_texts_are_read_back_in_every_pattern():
    from stegomine.stego.raw import Layout, RawReader
    from tools.benchmark import texts

    data = b"Meet at the north gate at nine."
    for name, pattern in texts.PATTERNS.items():
        rgb = photo(96, 64)
        before = rgb.copy()
        texts.embed(rgb, data, pattern, np.random.default_rng(4))
        changed = (before ^ rgb).any(axis=2).sum()
        assert 0 < changed <= len(data) * 8 + 32, name
        read = RawReader(texts.as_image(rgb), pattern.layout)
        if pattern.front == "random":
            bits = np.unpackbits(np.frombuffer(read.read(0, read.capacity), np.uint8))
            assert any(data in np.packbits(bits[shift:]).tobytes() for shift in range(8))
        elif pattern.front != "scattered":
            offset = 4 if pattern.front == "size" else 0
            assert read.read(offset, len(data)) == data, name
    assert texts.PATTERNS[texts.STANDARD].layout == Layout()


def test_a_text_run_repeats_and_compares(text_folder, monkeypatch):
    from tools.benchmark import texts

    cases = [
        texts.TextCase(kind, 40, pattern)
        for kind in ("prose", "UTF-8", "random bytes")
        for pattern in (texts.STANDARD, "size in 4 bytes")
    ]
    # Windows starts new processes, which would not know the small lists of this test.
    monkeypatch.setattr(texts, "ProcessPoolExecutor", ThreadPoolExecutor)
    monkeypatch.setattr(texts, "CASES", cases)
    monkeypatch.setattr(texts, "ANALYSIS_CASES", [texts.TextCase("prose", 200)])
    results = []
    for name in ("first", "second"):
        texts.run(text_folder, "tuning", 4, 2, text_folder / name, 1)
        header, rows = run.read(text_folder / name)
        assert header["commit"] is None or re.fullmatch(r"[0-9a-f]{40}", header["commit"])
        for row in rows:
            row.pop("seconds", None)
        results.append(rows)
    assert results[0] == results[1]
    rows = results[0]
    # The photograph also appears resized and recolored. The small file is only searched unchanged.
    assert sum(row["case"] is None for row in rows) == 4
    assert sum(row["case"] is not None for row in rows) == 6 * 4 + 2
    assert all(row["text"] for row in rows if row["case"] and row["case"][0] == "prose")
    assert not any(row["text"] for row in rows if row["case"] and row["case"][0] == "random bytes")
    for row in rows:
        row["seconds"] = 0.01
    text = texts.render(header, rows)
    assert "| prose | " in text and "statistical tests" in text
    worse = [{**row, "text": False} for row in rows]
    # The rows of the statistical tests are left out, because a result can lack them.
    lost = sum(row["text"] for row in rows if row["case"] and "levels" not in row)
    assert f"| all | 0 | {lost} |" in texts.compare(rows, worse)
    with pytest.raises(ValueError, match="same cases"):
        texts.compare(rows, rows[1:])


def test_only_the_chosen_sets_are_fetched_and_zip_files_are_read(tmp_path, monkeypatch):
    small_catalog(tmp_path, monkeypatch, [b"one", b"two"])
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        archive.writestr("../a.txt", "first text")
        archive.writestr("b.txt", "second text")
    (tmp_path / "archives" / "set.zip").write_bytes(packed.getvalue())
    names = [hashlib.sha256(text).hexdigest() for text in (b"first text", b"second text")]
    source = {"url": "https://example.invalid/set.zip", "sha256": "0" * 64, "bytes": 1}
    rows = [["tuning", "prose", 0, "../a.txt", names[0]], ["test-3", "prose", 0, "b.txt", names[1]]]
    catalog.TEXTS.write_text(json.dumps({"sources": [source], "texts": rows}))
    catalog.fetch(tmp_path, ["tuning"])
    assert [path.name for path in (tmp_path / "texts").iterdir()] == names[:1]
    assert catalog.read(tmp_path, catalog.catalog("texts")[1][0], "texts") == b"first text"


def test_downloads_name_themselves_and_need_https(monkeypatch):
    # The archive of Ubuntu answers 403 to the name that Python's downloader uses.
    asked = []
    monkeypatch.setattr(
        catalog.urllib.request, "urlopen", lambda request, timeout: asked.append(request)
    )
    catalog._open("https://example.invalid/a.deb")
    assert asked[0].get_header("User-agent") == "benchmark-download/1.0"
    with pytest.raises(ValueError, match="HTTPS"):
        catalog._open("http://example.invalid/a.deb")


def test_lost_connections_are_tried_again_and_refusals_are_not(monkeypatch):
    waits = []
    monkeypatch.setattr(catalog.time, "sleep", waits.append)
    answers = [ConnectionResetError(), None]

    def action():
        answer = answers.pop(0)
        if answer:
            raise answer

    catalog._patiently(action)
    assert waits == [1] and not answers
    answers += [catalog.urllib.error.HTTPError("", 403, "", {}, None), None]
    with pytest.raises(catalog.urllib.error.HTTPError):
        catalog._patiently(action)
    assert waits == [1]


def test_size_ranges_are_checked_against_what_was_hidden():
    case = Case("RG", (0, 1), "scattered", 0.25)
    assert case.size(8_000) == 1_000
    wide = next(case for case in CASES if case.name == "RGB plane 0, scattered, 10%")
    small = next(case for case in CASES if case.name == "RGB plane 0, scattered, 1%")
    size = wide.size(80_000)
    assert size == 3_000

    def row(case, low, high):
        return {"group": "artwork", "case": case, "pixels": 80_000, "size": [low, high]}

    rows = [row(wide.name, 2_000, 4_000)] * 3 + [row(wide.name, 1_000, 2_000)]
    rows += [row(small.name, 5_000, 9_000), row("RGB plane 0, LSB matching, 1%", 1, 2)]
    text = "\n".join(report._sizes(rows, ["artwork"]))
    assert "| 5% filled or more | 75.0% (30.1% to 95.4%), 3 of 4 | 25.0% | 2.0 |" in text
    assert "| under 5% filled | 0.0% (0.0% to 79.3%), 0 of 1 | 0.0% | 1.8 |" in text


def test_the_shown_rates_are_counted_from_saved_results(monkeypatch, tmp_path):
    def row(group, case=None, **levels):
        return {"group": group, "case": case, "levels": {"a": "ordinary", "b": "ordinary"} | levels}

    tests = [
        row("artwork", a="anomaly", b="anomaly"),
        row("artwork", a="mixed"),
        row("clip art", b="anomaly"),
        row("clip art"),
        # None of these are ordinary images.
        row("generated", a="anomaly"),
        row("artwork", "some case", a="anomaly"),
        row("small PNG files", a="anomaly"),
    ]
    texts = [
        {"group": "artwork", "case": None, "text": False, "other": 0},
        {"group": "small PNG files", "case": None, "text": False, "other": 2},
        {"group": "artwork", "case": ["prose", 12, "RGB"], "text": True},
    ]
    saved = {"tests": tests, "texts": texts}
    monkeypatch.setattr(rates, "read", lambda name: ({"set": "s", "version": "v"}, saved[name]))
    monkeypatch.setattr(rates, "PATH", tmp_path / "rates.py")
    rates.write("tests", "texts")
    found = {}
    exec((tmp_path / "rates.py").read_text(), found)  # noqa: S102
    found = found["RATES"]
    assert found["groups"] == {"artwork": 2, "clip art": 2}
    assert found["any"] == {"artwork": 1, "clip art": 1}
    assert found["alarms"] == [2, 1, 1]
    assert found["tests"]["a"]["anomaly"] == {"artwork": 1, "clip art": 0}
    assert found["tests"]["a"]["mixed"] == {"artwork": 1, "clip art": 0}
    assert found["readable"] == {
        "images": 1,
        "found": 0,
        "small_files": 1,
        "found_in_small_files": 1,
    }

import copy
import hashlib
import json
import random
from pathlib import Path

import numpy as np
import pytest
from conftest import photo, png_bytes
from test_experiments import API, CONFIGURATIONS, SEED, app, assert_error, client, start, trial
from test_report import HOSTILE, Page

from stegomine import config
from stegomine.analysis.findings import ESTIMATES

__all__ = ["app", "client"]
GOLDEN = Path(__file__).parent / "data" / "experiment-1.1.0.json"
GOLDEN_2 = GOLDEN.with_name("experiment-1.4.0.json")
MESSAGE = b"the vault opens at nine"


def stable_scene():
    """A shaded scene with grain. It never depends on a library version."""
    raw = hashlib.shake_256(b"stegomine-test-scene").digest(240 * 320 * 3)
    grain = np.frombuffer(raw, np.uint8).reshape(240, 320, 3) % 5
    y, x = np.mgrid[0:240, 0:320]
    shade = np.stack([40 + x // 3 + y // 5, 60 + y // 2, 200 - x // 4], axis=2)
    return (shade + grain).astype(np.uint8)


def upload(client, pixels, name="scene.png"):
    files = {"file": (name, png_bytes(pixels), "image/png")}
    return client.post(f"{API}/images", files=files).json()["id"]


def run_all(client, pixels=None, content=None, name="scene.png", configurations=CONFIGURATIONS):
    image = upload(client, photo() if pixels is None else pixels, name)
    form = {} if content is None else {"payload_type": "text"}
    experiment = start(client, image, content, **form).json()["id"]
    for settings in configurations:
        assert trial(client, experiment, content, **settings).status_code == 201
    return experiment


def export(client, experiment, **options):
    return client.post(f"{API}/experiments/{experiment}/export", json=options)


def check(client, content, experiment=None):
    data = {} if experiment is None else {"experiment_id": experiment}
    files = {"file": ("results.json", content)}
    return client.post(f"{API}/experiments/recipe", files=files, data=data)


@pytest.fixture
def saved(client):
    return json.loads(export(client, run_all(client), format="json").content)


def test_export_repeats_with_the_same_result(client, saved):
    recipe = check(client, json.dumps(saved)).json()
    assert recipe["differences"] is None
    assert recipe["payload"]["seed"] == SEED
    assert [item["seed"] for item in recipe["trials"]] == [None, SEED, SEED, SEED, None]
    settings = [
        {"channels": s["channels"], "planes": [str(p) for p in s["planes"]]}
        | {"placement": s["placement"]}
        | ({"seed": item["seed"]} if item["seed"] else {})
        for item in recipe["trials"]
        for s in [item["settings"]]
    ]
    repeated = run_all(client, configurations=settings)
    assert check(client, json.dumps(saved), repeated).json()["differences"] == []


def test_stored_experiment_gives_the_same_result_on_every_system(client):
    """The file was made on Linux. Windows and other library versions must agree with it."""
    experiment = run_all(client, stable_scene())
    assert check(client, GOLDEN.read_bytes(), experiment).json()["differences"] == []


def test_files_from_version_1_are_compared_by_what_they_hold(client):
    old = json.loads(GOLDEN.read_bytes())
    assert old["format_version"] == 1
    assert "weighted" not in old["original"]["channels"][0]
    experiment = run_all(client, stable_scene())
    # Rules have changed since, so the same figures may now give another level.
    assert check(client, json.dumps(old), experiment).json()["differences"] == []
    old["original"]["channels"][0]["histogram"][5] += 1
    old["trials"][1]["channels"][2]["sample_pair_estimate"] += 1e-6
    found = check(client, json.dumps(old), experiment).json()["differences"]
    assert [(item["trial"], item["figure"]) for item in found] == [
        (None, "Histograms"),
        (2, "Sample pair estimates"),
    ]


@pytest.mark.parametrize(
    "path",
    [
        ["trials", 0, "channels", 0, "weighted", "planes", 3, "bands", 7],
        ["original", "channels", 2, "weighted", "planes", 0, "estimate"],
        ["trials", 0, "channels", 1, "weighted", "residual"],
    ],
)
def test_changed_plane_estimates_are_noticed(client, saved, path):
    experiment = run_all(client)
    value = saved
    for key in path:
        value = value[key]
    put(saved, path, value + 1e-7)
    found = check(client, json.dumps(saved), experiment).json()["differences"]
    assert [item["figure"] for item in found] == ["Replaced bits"]


def test_files_from_version_2_give_the_same_result(client):
    old = json.loads(GOLDEN_2.read_bytes())
    assert (old["format_version"], old["tool_version"]) == (2, "1.4.0")
    assert "places" in old["original"]["findings"][0]
    assert "kind" not in old["original"]["findings"][0]
    experiment = run_all(client, stable_scene())
    assert check(client, json.dumps(old), experiment).json()["differences"] == []


def test_versions_do_not_mix(client, saved):
    """Each version has its exact fields."""
    files = [json.loads(GOLDEN.read_bytes()), json.loads(GOLDEN_2.read_bytes()), saved]
    for number, file in enumerate(files, 1):
        for other in {1, 2, 3} - {number}:
            changed = json.dumps(file | {"format_version": other})
            assert_error(check(client, changed), 422, "invalid_recipe")


def test_export_holds_the_evidence_of_each_finding(client, saved):
    assert saved["format_version"] == 3
    shown = client.post(f"{API}/experiments/recipe", files={"file": ("a.json", json.dumps(saved))})
    assert shown.status_code == 200
    for item in saved["trials"][0]["findings"]:
        assert item["kind"] == ("estimate" if item["id"] in ESTIMATES else "statistical")


def test_changed_figures_are_listed(client, saved):
    experiment = run_all(client)
    changed = copy.deepcopy(saved)
    changed["trials"][1]["quality"]["mse"] += 1e-9
    changed["trials"][1]["quality"]["ssim"] += 1e-8
    changed["trials"][1]["embed_ms"] = 9999.0
    changed["trials"][2]["channels"][0]["histogram"][5] += 1
    changed["trials"][3]["pixels_sha256"] = "0" * 64
    changed["trials"][4]["findings"][0]["level"] = "suspected"
    changed["trials"][4]["recovered"] = False
    found = check(client, json.dumps(changed), experiment).json()["differences"]
    assert [(item["trial"], item["figure"]) for item in found] == [
        (2, "MSE"),
        (3, "Histograms"),
        (4, "Pixels of the result"),
        (5, "Recovered"),
        (5, "Test results"),
    ]
    assert (found[3]["expected"], found[3]["found"]) == ("No", "Yes")


def test_other_images_payloads_and_missing_trials_are_noticed(client, saved):
    other = run_all(client, photo(seed=4), configurations=CONFIGURATIONS[:1])
    found = check(client, json.dumps(saved), other).json()["differences"]
    names = [(item["trial"], item["figure"]) for item in found]
    assert names[0] == (None, "Image")
    assert (5, "Not repeated") in names
    message = run_all(client, content=MESSAGE)
    found = check(client, json.dumps(saved), message).json()["differences"]
    assert (None, "Payload") in [(item["trial"], item["figure"]) for item in found]


def test_private_payloads_leave_no_fingerprints_unless_asked(client):
    experiment = run_all(client, content=MESSAGE)
    plain = export(client, experiment, format="json").json()
    assert plain["payload"] == {"kind": "text", "size_bytes": 23, "seed": None, "sha256": None}
    assert all(item["pixels_sha256"] is None for item in plain["trials"])
    marked = export(client, experiment, format="json", fingerprints=True).json()
    assert len(marked["payload"]["sha256"]) == 64
    assert all(len(item["pixels_sha256"]) == 64 for item in marked["trials"])
    page = export(client, experiment, format="html").text
    assert marked["payload"]["sha256"] not in page
    assert marked["trials"][0]["pixels_sha256"] not in page
    for content in (json.dumps(marked), json.dumps(plain), page):
        assert "vault" not in content
        assert "payload.bin" not in content
        assert "private name" not in content

    # The same length with other content is found through the figures or the fingerprint.
    other = run_all(client, content=MESSAGE.replace(b"nine", b"five"))
    assert check(client, json.dumps(plain), experiment).json()["differences"] == []
    for data in (plain, marked):
        assert check(client, json.dumps(data), other).json()["differences"]


def test_html_holds_the_figures_and_no_active_content(client):
    experiment = run_all(client, name=f"{HOSTILE}.png")
    response = export(client, experiment)
    assert response.headers["content-type"].startswith("text/html")
    assert "attachment" in response.headers["content-disposition"]
    page = Page(response.text)
    figures = client.get(f"{API}/experiments/{experiment}").json()["trials"]
    for item in figures:
        assert f"{item['quality']['psnr']:.2f} dB" in page.text
        assert f"{item['quality']['ssim']:.6f}" in page.text
        assert item["pixels_sha256"] in page.text
    assert "not proof" in page.text
    assert "Replaced bits, plane 3" in page.text
    for name in ("Replaced bits", "In order", "Chi-square", "Sample pairs"):
        assert name in page.text
    assert "script" not in page.tags
    assert not [name for name, _ in page.attributes if name.startswith("on")]


def test_export_needs_a_finished_trial(client):
    experiment = start(client, upload(client, photo())).json()["id"]
    assert_error(export(client, experiment), 422, "nothing_to_export")
    assert_error(export(client, "missing"), 404, "experiment_not_found")


def put(data, path, value):
    *parents, last = path
    for key in parents:
        data = data[key]
    data[last] = value


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (["format"], "other"),
        (["format_version"], 4),
        (["format_version"], True),
        (["extra"], 1),
        (["trials"], []),
        (["trials", 0, "extra"], 1),
        (["trials", 0, "number"], 2),
        (["trials", 0, "seed"], SEED),
        (["trials", 1, "seed"], None),
        (["trials", 1, "seed"], "0" * 15 + "\n"),
        (["trials", 1, "seed"], "../../etc/passwd"),
        (["trials", 0, "settings", "channels"], "BGR"),
        (["trials", 0, "settings", "planes"], [8]),
        (["trials", 0, "settings", "planes"], [0, 0]),
        (["trials", 2, "settings", "planes"], [0, 1, 2, 3]),
        (["trials", 0, "settings", "bits"], 2),
        (["trials", 0, "settings", "bits"], "1"),
        (["trials", 0, "quality", "mse"], float("nan")),
        (["trials", 0, "quality", "mse"], float("inf")),
        (["trials", 0, "quality", "channels"], {}),
        (["trials", 0, "quality", "changed_pixels"], -1),
        (["trials", 0, "channels", 0, "histogram"], [1] * 255),
        (["trials", 0, "channels", 0, "weighted", "planes"], []),
        (["trials", 0, "channels", 0, "weighted", "planes", 0, "bands"], [0.5] * 65),
        (["trials", 0, "channels", 0, "weighted", "planes", 0, "estimate"], float("nan")),
        (["trials", 0, "findings", 0, "places"], [{"plane": 9, "channels": ["R"]}]),
        (["payload", "size_bytes"], 0),
        (["payload", "size_bytes"], config.MAX_PAYLOAD_BYTES + 1),
        (["payload", "seed"], None),
        (["payload", "kind"], "file"),
        (["image", "width"], 0),
        (["image", "filename"], "a" * 300),
        (["created_at"], "yesterday"),
    ],
)
def test_changed_files_are_refused(client, saved, path, value):
    put(saved, path, value)
    assert_error(check(client, json.dumps(saved)), 422, "invalid_recipe")


@pytest.mark.parametrize(
    "content", [b"", b"null", b"[]", b"{}", b"\xff\xfe", b"[" * 100_000, b'{"a":' * 100_000]
)
def test_other_files_are_refused(client, content):
    assert_error(check(client, content), 422, "invalid_recipe")


def test_large_files_are_refused(client):
    content = b" " * (config.MAX_RECIPE_BYTES + 1)
    assert_error(check(client, content), 413, "recipe_too_large")


def test_largest_export_can_be_opened_again(client, monkeypatch):
    settings = [{"channels": "RGB", "planes": [str(plane)]} for plane in range(8)]
    settings += [{"channels": name, "planes": ["0"]} for name in ("R", "G", "B", "RG")]
    content = export(client, run_all(client, configurations=settings), format="json").content
    assert len(content) < config.MAX_RECIPE_BYTES / 2
    assert len(check(client, content).json()["trials"]) == config.MAX_TRIALS


def test_names_from_a_file_are_cleaned(client, saved):
    saved["image"]["filename"] = "../../\u202egnp.exe\x00"
    assert check(client, json.dumps(saved)).json()["image"]["filename"] == "gnp.exe"


def test_errors_do_not_repeat_the_file(client, saved):
    saved["SECRET-FIELD"] = "SECRET-VALUE"
    assert "SECRET" not in check(client, json.dumps(saved)).text


def test_damaged_files_never_crash(client, saved):
    """Random damage is either refused or read as a valid file."""
    choose = random.Random(11)
    content = json.dumps(saved).encode()
    for _ in range(300):
        damaged = bytearray(content)
        for _ in range(choose.randint(1, 4)):
            at = choose.randrange(len(damaged))
            if choose.random() < 0.5:
                damaged[at] = choose.randrange(256)
            else:
                del damaged[at : at + choose.randint(1, 2000)]
        assert check(client, bytes(damaged)).status_code in (200, 422)

import hashlib
import logging
import time

import numpy as np
import pytest
from conftest import noise, photo, png_bytes
from fastapi.testclient import TestClient

from stegomine import config
from stegomine.analysis.colors import check_colors
from stegomine.analysis.findings import statistical_findings
from stegomine.analysis.statistics import measure
from stegomine.api.app import create_app
from stegomine.api.store import ExperimentStore, PayloadRecord
from stegomine.core.image import load_png, pixel_hash
from stegomine.errors import StegomineError
from stegomine.experiments import payloads, runner
from stegomine.forensics.compare import compare
from stegomine.stego.container import Payload, PayloadType
from stegomine.stego.engine import EmbedSettings, embed

API = "/api/v1"
SEED = "00ff10203040506f"
CONFIGURATIONS = [
    {"channels": "RGB", "bits": "1"},
    {"channels": "RGB", "bits": "1", "placement": "scattered", "seed": SEED},
    {"channels": "RG", "bits": "4", "placement": "scattered", "seed": SEED},
    {"channels": "B", "planes": ["3"], "placement": "scattered", "seed": SEED},
    {"channels": "RGB", "planes": ["6", "0"]},
]


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path / "missing")


@pytest.fixture
def client(app):
    return TestClient(app, base_url="http://127.0.0.1:8000")


@pytest.fixture
def image_id(client):
    files = {"file": ("scene.png", png_bytes(photo()), "image/png")}
    return client.post(f"{API}/images", files=files).json()["id"]


def start(client, image_id, content=None, **form):
    if content is None:
        form = {"payload_type": "test_data", "payload_bytes": 5000, "payload_seed": SEED, **form}
    files = None if content is None else {"file": ("private name.txt", content)}
    return client.post(f"{API}/experiments", data={"image_id": image_id, **form}, files=files)


def trial(client, experiment, content=None, **form):
    files = None if content is None else {"file": ("private name.txt", content)}
    url = f"{API}/experiments/{experiment}/trials"
    return client.post(url, data=form, files=files)


def assert_error(response, status, code):
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)


def test_test_data_never_changes():
    """Stored values: other versions and systems must produce the same bytes."""
    payload = payloads.generate(bytes.fromhex(SEED), 1000)
    assert payload.content[:8].hex() == "686e7349bf4585fe"
    assert (
        hashlib.sha256(payload.content).hexdigest()
        == "538f9841d6187db5dca7976fe66e141f6adeca24ff279a2c4decfb9d640268f6"
    )
    assert payloads.generate(bytes.fromhex(SEED), 10).content == payload.content[:10]
    assert payloads.generate(bytes(8), 10).content != payload.content[:10]


def test_pixel_hash_never_changes():
    pixels = np.arange(24, dtype=np.uint8).reshape(2, 4, 3)
    assert pixel_hash(pixels) == "75962477c6b6d01e8a51529e5bc17284a4baeb85c496b886416813062ba4fec8"
    assert pixel_hash(pixels.reshape(4, 2, 3)) != pixel_hash(pixels)


@pytest.mark.parametrize("form", CONFIGURATIONS)
def test_trial_matches_the_engines(client, image_id, form):
    experiment = start(client, image_id).json()
    result = trial(client, experiment["id"], **form).json()

    cover = photo()
    planes = [int(plane) for plane in form["planes"]] if "planes" in form else None
    settings = EmbedSettings(
        form["channels"], int(form.get("bits", 1)), "seed" in form, planes and tuple(planes)
    )
    seed = bytes.fromhex(SEED) if "seed" in form else None
    payload = payloads.generate(bytes.fromhex(SEED), 5000)
    stego = embed(cover, payload, settings, seed=seed)
    expected, channels = compare(cover, stego), measure(stego)
    assert result["pixels_sha256"] == pixel_hash(stego)
    assert result["quality"]["mse"] == expected.mse
    assert result["quality"]["channels"]["B"]["ssim"] == expected.channels["B"].ssim
    assert result["channels"][2]["histogram"] == list(channels[2].histogram)
    assert [item["measured"] for item in result["findings"]] == [
        item.measured for item in statistical_findings(channels, check_colors(stego))
    ]
    assert result["recovered"] is True
    assert result["settings"]["planes"] == list(settings.planes)
    assert result["seed"] == form.get("seed")
    assert (result["number"], result["payload_bytes"]) == (1, 5000)
    assert result["embed_ms"] > 0
    assert result["extract_ms"] > 0


def test_baseline_describes_the_unchanged_image(client, image_id):
    experiment = start(client, image_id).json()
    channels = measure(photo())
    assert experiment["channels"][0]["histogram"] == list(channels[0].histogram)
    assert {item["id"] for item in experiment["findings"]} == {
        "replaced_bits",
        "data_in_order",
        "chi_square",
        "sample_pairs",
        "impossible_colors",
    }
    assert experiment["payload"] == {"kind": "test_data", "size_bytes": 5000, "seed": SEED}
    assert "not proof" in experiment["notice"]


def test_every_trial_recovers_and_repeats_exactly(client, image_id):
    hashes = []
    for _ in range(2):
        experiment = start(client, image_id).json()["id"]
        results = [trial(client, experiment, **form).json() for form in CONFIGURATIONS]
        assert all(item["recovered"] for item in results)
        hashes.append([item["pixels_sha256"] for item in results])
        stored = client.get(f"{API}/experiments/{experiment}").json()
        assert [item["number"] for item in stored["trials"]] == [1, 2, 3, 4, 5]
        assert stored["trials"] == results
    assert hashes[0] == hashes[1]


@pytest.mark.parametrize("kind", ["test_data", "text", "file"])
def test_opened_result_has_the_pixels_of_its_trial(client, image_id, kind):
    content = None if kind == "test_data" else b"line one\r\nline two"
    form = {} if kind == "test_data" else {"payload_type": kind}
    experiment = start(client, image_id, content, **form).json()["id"]
    settings = CONFIGURATIONS[3]
    result = trial(client, experiment, content, **settings).json()

    data = {"payload_type": kind, **settings}
    if kind == "test_data":
        data |= {"payload_bytes": 5000, "payload_seed": SEED}
    files = content and {"file": ("payload.bin", content)}
    opened = client.post(f"{API}/images/{image_id}/embed", data=data, files=files).json()
    assert opened["embed"]["pixels_sha256"] == result["pixels_sha256"]


def test_missing_seed_is_chosen_and_recorded(client, image_id):
    experiment = start(client, image_id).json()["id"]
    first, second = (trial(client, experiment, placement="scattered").json() for _ in range(2))
    assert len(first["seed"]) == 16
    assert first["seed"] != second["seed"]
    again = trial(client, experiment, placement="scattered", seed=first["seed"]).json()
    assert again["pixels_sha256"] == first["pixels_sha256"]


def test_image_that_already_holds_a_payload():
    earlier = embed(photo(), Payload(PayloadType.TEXT, b"earlier"), EmbedSettings("R"))
    payload = payloads.generate(bytes(8), 500)
    result = runner.run(earlier, payload, EmbedSettings("RGB", planes=(2,)), None)
    assert result.recovered


def test_failed_recovery_is_reported(monkeypatch):
    monkeypatch.setattr(
        runner.engine, "extract", lambda *_, **__: (None, Payload(PayloadType.FILE, b"other", "a"))
    )
    result = runner.run(photo(), payloads.generate(bytes(8), 50), EmbedSettings(), None)
    assert result.recovered is False


@pytest.mark.parametrize(
    ("form", "code"),
    [
        ({"payload_type": "video"}, "invalid_request"),
        ({"payload_bytes": 0}, "invalid_request"),
        ({"payload_bytes": config.MAX_PAYLOAD_BYTES + 1}, "invalid_request"),
        ({"payload_seed": "FF" * 8}, "invalid_request"),
        ({"payload_seed": f"{SEED}\n"}, "invalid_request"),
        ({"payload_type": "file"}, "unexpected_test_data"),
    ],
)
def test_bad_experiments(client, image_id, form, code):
    assert_error(start(client, image_id, **form), 422, code)


def test_test_data_needs_size_and_seed(client, image_id):
    data = {"image_id": image_id, "payload_type": "test_data"}
    assert_error(client.post(f"{API}/experiments", data=data), 422, "missing_test_data")
    assert_error(start(client, image_id, b"x", payload_type="test_data"), 422, "missing_test_data")


@pytest.mark.parametrize(
    ("form", "code"),
    [
        ({"channels": "BGR"}, "invalid_channels"),
        ({"bits": "5"}, "invalid_bits"),
        ({"planes": ["9"]}, "invalid_planes"),
        ({"planes": ["1"], "bits": "1"}, "invalid_planes"),
        ({"seed": SEED}, "invalid_seed"),
        ({"placement": "spiral"}, "invalid_request"),
    ],
)
def test_bad_trials_are_refused_and_not_stored(client, image_id, form, code):
    experiment = start(client, image_id).json()["id"]
    assert_error(trial(client, experiment, **form), 422, code)
    assert client.get(f"{API}/experiments/{experiment}").json()["trials"] == []


def test_payload_that_does_not_fit_leaves_the_experiment_usable(client, image_id):
    experiment = start(client, image_id, payload_bytes=20_000).json()["id"]
    assert_error(trial(client, experiment, channels="B"), 422, "capacity_exceeded")
    assert trial(client, experiment).status_code == 201


def test_payload_must_stay_the_same(client, image_id):
    experiment = start(client, image_id, b"first", payload_type="text").json()["id"]
    assert_error(trial(client, experiment, b"other"), 422, "payload_changed")
    assert_error(trial(client, experiment), 422, "empty_message")
    assert trial(client, experiment, b"first").json()["recovered"]
    generated = start(client, image_id).json()["id"]
    assert_error(trial(client, generated, b"extra"), 422, "missing_test_data")


def test_limits(client, image_id, monkeypatch):
    monkeypatch.setattr(config, "MAX_TRIALS", 1)
    monkeypatch.setattr(config, "MAX_EXPERIMENTS", 2)
    ids = [start(client, image_id).json()["id"] for _ in range(3)]
    assert_error(client.get(f"{API}/experiments/{ids[0]}"), 404, "experiment_not_found")
    assert trial(client, ids[2]).status_code == 201
    assert_error(trial(client, ids[2]), 422, "too_many_trials")


def test_removal(client, image_id):
    first, second = (start(client, image_id).json()["id"] for _ in range(2))
    assert client.delete(f"{API}/experiments/{first}").status_code == 204
    assert_error(client.get(f"{API}/experiments/{first}"), 404, "experiment_not_found")
    client.delete(f"{API}/images/{image_id}")
    assert_error(client.get(f"{API}/experiments/{second}"), 404, "experiment_not_found")


def test_expiry():
    now = [0.0]
    store = ExperimentStore(clock=lambda: now[0])
    details = {
        "image_id": "a",
        "filename": "a.png",
        "image_sha256": "",
        "pixels_sha256": "",
        "width": 1,
        "height": 1,
        "payload": PayloadRecord("text", 1, ""),
        "channels": (),
        "findings": (),
    }
    item = store.add(**details)
    now[0] = config.IMAGE_TTL_SECONDS - 1
    assert store.get(item.id) is item
    now[0] += config.IMAGE_TTL_SECONDS + 1
    with pytest.raises(StegomineError):
        store.get(item.id)


def test_expired_experiments_are_removed_without_any_request(app, monkeypatch):
    monkeypatch.setattr(config, "CLEANUP_SECONDS", 0.01)
    monkeypatch.setattr(config, "IMAGE_TTL_SECONDS", 1.0)
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        image = client.post(f"{API}/images", files={"file": ("a.png", png_bytes(noise()))})
        start(client, image.json()["id"], payload_bytes=10)
        store = app.state.experiments
        assert len(store._items) == 1
        deadline = time.monotonic() + 10
        while store._items and time.monotonic() < deadline:
            time.sleep(0.02)
        assert not store._items


def test_no_payload_content_is_kept_returned_or_logged(app, client, image_id, caplog):
    caplog.set_level(logging.DEBUG)
    message = b"THE-HIDDEN-MESSAGE"
    created = start(client, image_id, message, payload_type="file")
    experiment = created.json()["id"]
    result = trial(client, experiment, message)
    listed = client.get(f"{API}/experiments/{experiment}")
    stored = app.state.experiments.get(experiment)
    ours = [r.getMessage() for r in caplog.records if not r.name.startswith("httpx")]
    digest = hashlib.sha256(message).hexdigest()
    for output in [created.text, result.text, listed.text, *ours]:
        assert "THE-HIDDEN" not in output
        assert "private name" not in output
        assert digest not in output
    assert "THE-HIDDEN" not in repr(stored)
    assert not any(isinstance(value, np.ndarray) for value in vars(stored).values())


def test_trials_leave_the_session_images_alone(app, client, image_id):
    experiment = start(client, image_id).json()["id"]
    for form in CONFIGURATIONS:
        trial(client, experiment, **form)
    assert [item["id"] for item in client.get(f"{API}/images").json()] == [image_id]
    image = app.state.store.get(image_id).image
    assert np.array_equal(image.rgb, load_png(png_bytes(photo())).rgb)


def test_foreign_origins_cannot_start_experiments(client, image_id):
    response = client.post(
        f"{API}/experiments",
        data={"image_id": image_id, "payload_type": "test_data"},
        headers={"origin": "http://evil.example"},
    )
    assert_error(response, 403, "origin_not_allowed")

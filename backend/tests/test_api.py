import base64
import hashlib
import io
import logging
import mimetypes
import struct
import tempfile
import time
import zlib

import numpy as np
import pytest
from conftest import PASSWORD, noise, png_bytes, raw_png
from fastapi.testclient import TestClient
from PIL import Image

from stegomine import config
from stegomine.api import routes
from stegomine.api.app import create_app
from stegomine.api.store import ImageStore
from stegomine.core.image import load_png
from stegomine.stego import container, lsb
from stegomine.stego.container import PayloadType

API = "/api/v1"


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path / "missing")


@pytest.fixture
def client(app):
    return TestClient(app, base_url="http://127.0.0.1:8000")


@pytest.fixture
def original():
    return png_bytes(noise(200, 150))


@pytest.fixture
def image_id(client, original):
    return upload(client, original).json()["id"]


def upload(client, data, name="cover.png"):
    return client.post(f"{API}/images", files={"file": (name, data, "image/png")})


def hide(client, image_id, data=None, file=None, **options):
    form = {"payload_type": "file" if file else "text", **(data or {}), **options}
    return client.post(
        f"{API}/images/{image_id}/embed", data=form, files={"file": file} if file else None
    )


def assert_error(response, status, code):
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)
    return response.json()["error"]


def test_health(client):
    body = client.get(f"{API}/health").json()
    assert body["status"] == "ok"
    assert body["max_image_bytes"] == config.MAX_IMAGE_BYTES


def test_upload_reports_real_properties(client, original):
    response = upload(client, original)
    assert response.status_code == 201
    body = response.json()
    assert (body["width"], body["height"]) == (200, 150)
    assert body["sha256"] == hashlib.sha256(original).hexdigest()
    assert body["file_bytes"] == len(original)
    assert body["embed"] is None
    assert client.get(f"{API}/images/{body['id']}").json() == body


def test_text_journey(client, image_id, original):
    message = "Meet at 21:00. यह गुप्त है 🔐"
    response = hide(client, image_id, text=message)
    assert response.status_code == 201
    stego = response.json()
    assert stego["embed"]["source_id"] == image_id
    assert stego["embed"]["payload_bytes"] == len(message.encode())
    assert stego["filename"] == "cover-stego.png"

    # Go through the download, as a recipient would.
    download = client.get(f"{API}/images/{stego['id']}/file", params={"download": True})
    assert download.headers["content-disposition"].startswith("attachment")
    received = upload(client, download.content).json()["id"]
    found = client.post(f"{API}/images/{received}/detect").json()
    assert found["status"] == "found"
    assert not found["payloads"][0]["encrypted"]
    result = client.post(f"{API}/images/{received}/extract", json={}).json()
    assert result["text"] == message
    assert result["integrity"] == "verified"
    assert not result["authenticated"]

    # The original is untouched.
    assert client.get(f"{API}/images/{image_id}/file").content == original


def test_encrypted_file_journey(client, image_id):
    content = bytes(range(256)) * 20
    stego = hide(
        client,
        image_id,
        file=("../../secret plan.bin", content),
        channels="RB",
        bits="2",
        placement="scattered",
        encrypt="true",
        password=PASSWORD,
    ).json()
    assert stego["embed"]["settings"] == {
        "channels": "RB",
        "bits": 2,
        "planes": [1, 0],
        "placement": "scattered",
    }
    url = f"{API}/images/{stego['id']}/extract"
    assert_error(client.post(url, json={}), 422, "password_required")
    wrong = client.post(url, json={"password": "not the password"})
    assert_error(wrong, 422, "wrong_password_or_tampered")
    result = client.post(url, json={"password": PASSWORD}).json()
    assert base64.b64decode(result["content_base64"]) == content
    assert result["sha256"] == hashlib.sha256(content).hexdigest()
    assert result["filename"] == "secret plan.bin"
    assert result["authenticated"]
    assert result["text"] is None


def test_quality_figures_match_the_files(client, image_id, original):
    stego = hide(client, image_id, text="x" * 500, bits="3").json()
    data = client.get(f"{API}/images/{stego['id']}/file").content
    first = np.asarray(Image.open(io.BytesIO(original))).astype(float)
    second = np.asarray(Image.open(io.BytesIO(data))).astype(float)
    quality = stego["embed"]["quality"]
    assert quality["mse"] == pytest.approx(((first - second) ** 2).mean())
    assert quality["changed_pixels"] == (first != second).any(axis=2).sum()


def test_capacity_is_exact(client, image_id):
    options = {"channels": "G", "bits": 1, "encrypt": False, "filename": "a.bin"}
    room = client.post(f"{API}/images/{image_id}/capacity", json=options).json()["maximum_bytes"]
    settings = {"channels": "G", "bits": "1"}
    assert hide(client, image_id, file=("a.bin", b"z" * room), **settings).status_code == 201
    error = assert_error(
        hide(client, image_id, file=("a.bin", b"z" * (room + 1)), **settings),
        422,
        "capacity_exceeded",
    )
    assert error["details"]["maximum_bytes"] == room


def test_empty_payloads(client, image_id):
    assert_error(hide(client, image_id, text=""), 422, "empty_message")
    stego = hide(client, image_id, file=("empty.txt", b"")).json()
    result = client.post(f"{API}/images/{stego['id']}/extract", json={}).json()
    assert (result["size_bytes"], result["content_base64"]) == (0, "")


def test_clean_image_has_no_payload(client, image_id):
    found = client.post(f"{API}/images/{image_id}/detect").json()
    assert found == {"status": "none", "payloads": []}
    response = client.post(f"{API}/images/{image_id}/extract", json={})
    assert_error(response, 404, "no_payload_found")


def test_damaged_stego_image(client, image_id):
    stego = hide(client, image_id, text="fragile").json()
    pixels = np.array(
        Image.open(io.BytesIO(client.get(f"{API}/images/{stego['id']}/file").content))
    )
    pixels.reshape(-1)[600] ^= 1
    damaged = upload(client, png_bytes(pixels)).json()["id"]
    response = client.post(f"{API}/images/{damaged}/extract", json={})
    assert_error(response, 422, "payload_corrupted")


@pytest.mark.parametrize(
    ("data", "status", "code"),
    [
        (b"not an image", 415, "unsupported_format"),
        (b"\xff\xd8\xff\xe0", 415, "unsupported_format"),
        (b"", 422, "empty_file"),
        (png_bytes(noise())[:200], 422, "invalid_png"),
        (raw_png(1, 1, 16, 2, b"\0\1\2\3\4\5\6"), 415, "unsupported_png"),
        (raw_png(60_000, 60_000, 8, 2, b"\0"), 413, "image_too_large"),
    ],
)
def test_bad_uploads(client, data, status, code):
    assert_error(upload(client, data), status, code)


@pytest.mark.parametrize(
    ("options", "code"),
    [
        ({"channels": "XYZ"}, "invalid_channels"),
        ({"bits": "9"}, "invalid_bits"),
        ({"bits": "many"}, "invalid_request"),
        ({"placement": "diagonal"}, "invalid_request"),
        ({"planes": ["8"]}, "invalid_planes"),
        ({"planes": ["1", "1"]}, "invalid_planes"),
        ({"planes": ["0", "1", "2", "3", "4"]}, "invalid_planes"),
        ({"planes": ["3"], "bits": "1"}, "invalid_planes"),
        ({"planes": ["three"]}, "invalid_request"),
        ({"seed": "00" * 8}, "invalid_seed"),
        ({"seed": "xyz", "placement": "scattered"}, "invalid_request"),
        ({"seed": "00" * 9, "placement": "scattered"}, "invalid_request"),
        ({"encrypt": "true"}, "password_mismatch"),
        ({"password": PASSWORD}, "password_mismatch"),
        ({"encrypt": "true", "password": "short"}, "password_too_short"),
    ],
)
def test_bad_embed_options(client, image_id, options, code):
    assert_error(hide(client, image_id, text="hello", **options), 422, code)


def test_chosen_planes_and_seed(client, image_id):
    options = {"channels": "RG", "placement": "scattered", "seed": "00ff00ff00ff00ff"}
    first, second = (
        hide(client, image_id, text="hello", planes=["1", "4"], **options).json() for _ in range(2)
    )
    settings = {"channels": "RG", "bits": 2, "planes": [4, 1], "placement": "scattered"}
    assert first["embed"]["settings"] == settings
    assert first["sha256"] == second["sha256"]

    payload = client.post(f"{API}/images/{first['id']}/detect").json()["payloads"][0]
    assert payload["settings"] == settings
    assert (payload["version"], payload["seed"]) == (2, "00ff00ff00ff00ff")
    result = client.post(f"{API}/images/{first['id']}/extract", json={})
    assert result.json()["text"] == "hello"

    report = client.post(f"{API}/reports", json={"image_id": first["id"], "format": "json"}).json()
    assert report["payloads"][0]["planes"] == [4, 1]
    assert report["payloads"][0]["format_version"] == 2


def test_capacity_for_chosen_planes(client, image_id):
    url = f"{API}/images/{image_id}/capacity"
    by_planes = client.post(url, json={"channels": "RGB", "planes": [6, 2]})
    assert by_planes.json() == client.post(url, json={"channels": "RGB", "bits": 2}).json()
    assert_error(client.post(url, json={"planes": []}), 422, "invalid_planes")
    assert_error(client.post(url, json={"planes": [3], "bits": 1}), 422, "invalid_planes")


def test_oversized_message_and_payload(client, image_id, monkeypatch):
    assert_error(hide(client, image_id, text="x" * 1_200_000), 413, "payload_too_large")
    monkeypatch.setattr(config, "MAX_TEXT_BYTES", 10)
    assert_error(hide(client, image_id, text="x" * 11), 413, "payload_too_large")
    monkeypatch.setattr(config, "MAX_PAYLOAD_BYTES", 10)
    assert_error(hide(client, image_id, file=("a", b"x" * 11)), 413, "payload_too_large")


def test_output_that_could_not_be_reopened_is_refused(client, monkeypatch):
    flat = png_bytes(np.zeros((300, 300, 3), dtype=np.uint8))
    source = upload(client, flat).json()["id"]
    monkeypatch.setattr(config, "MAX_IMAGE_BYTES", len(flat) + 500)
    response = hide(client, source, file=("a", np.random.default_rng(0).bytes(20_000)))
    assert_error(response, 413, "output_too_large")
    assert len(client.get(f"{API}/images").json()) == 1


def test_request_size_limit(client, monkeypatch):
    monkeypatch.setattr(config, "MAX_REQUEST_BYTES", 1000)
    assert_error(upload(client, b"x" * 2000), 413, "request_too_large")

    def stream():
        for _ in range(20):
            yield b"x" * 100

    response = client.post(
        f"{API}/images",
        content=stream(),
        headers={"content-type": "multipart/form-data; boundary=b"},
    )
    assert response.status_code in (400, 413)


@pytest.mark.parametrize("host", ["evil.example", "127.0.0.1.evil.example", "", "192.168.1.5"])
def test_foreign_hosts_are_refused(client, host):
    response = client.get(f"{API}/health", headers={"host": host})
    assert_error(response, 403, "host_not_allowed")


@pytest.mark.parametrize("origin", ["https://evil.example", "null", "http://127.0.0.1:9999"])
def test_foreign_origins_cannot_write(client, original, origin):
    response = client.post(
        f"{API}/images", files={"file": ("a.png", original)}, headers={"origin": origin}
    )
    assert_error(response, 403, "origin_not_allowed")
    assert client.get(f"{API}/images").json() == []


def test_same_origin_can_write(client, original):
    response = client.post(
        f"{API}/images",
        files={"file": ("a.png", original)},
        headers={"origin": "http://127.0.0.1:8000"},
    )
    assert response.status_code == 201


def test_security_headers(client):
    headers = client.get(f"{API}/health").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in headers["content-security-policy"]
    assert headers["cache-control"] == "no-store"


def test_passwords_and_payloads_never_leak(client, image_id, caplog, monkeypatch):
    caplog.set_level(logging.DEBUG)
    secret, message = "hunter2-hunter2", "THE-HIDDEN-MESSAGE"
    embed = f"{API}/images/{image_id}/embed"
    extract = f"{API}/images/{image_id}/extract"
    bodies = [
        client.post(embed, data={"password": secret, "text": message}).text,
        client.post(extract, json={"password": secret * 200}).text,
        client.post(extract, json={"password": [secret]}).text,
        client.post(extract, content=f'{{"password": "{secret}"').text,
        client.get(f"{API}/images/{secret}").text,
    ]
    good = hide(client, image_id, text=message, encrypt="true", password=secret)
    bodies += [good.text, client.get(f"{API}/images").text]

    def explode(*_):
        raise RuntimeError(f"{secret} {message}")

    monkeypatch.setattr(routes.engine, "extract", explode)
    crash = client.post(extract, json={"password": secret})
    assert_error(crash, 500, "internal_error")
    bodies.append(crash.text)
    ours = [r.getMessage() for r in caplog.records if not r.name.startswith("httpx")]
    for output in [*bodies, *ours]:
        assert secret not in output
        assert message not in output


def test_uploads_are_not_spooled_to_disk(client, monkeypatch):
    rolled = []
    real = tempfile.SpooledTemporaryFile.rollover
    monkeypatch.setattr(
        tempfile.SpooledTemporaryFile, "rollover", lambda self: (rolled.append(1), real(self))
    )
    large = png_bytes(noise(1200, 1000))
    assert len(large) > 3_000_000
    assert upload(client, large).status_code == 201
    assert not rolled


def test_missing_images_and_path_traversal(client):
    assert_error(client.get(f"{API}/images/nope"), 404, "image_not_found")
    for path in ("..%2f..%2fetc%2fpasswd", "%2e%2e/%2e%2e/etc/passwd"):
        response = client.get(f"{API}/images/{path}/file")
        assert response.status_code == 404
        assert "root:" not in response.text


def test_static_files_cannot_escape(tmp_path):
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "index.html").write_text("app")
    (tmp_path / "private.txt").write_text("private")
    client = TestClient(create_app(tmp_path / "dist"), base_url="http://localhost")
    assert client.get("/").text == "app"
    assert client.get("/%2e%2e/private.txt").status_code == 404


def test_delete(client, image_id):
    assert client.delete(f"{API}/images/{image_id}").status_code == 204
    assert client.get(f"{API}/images/{image_id}").status_code == 404


def test_hostile_upload_name(client, original):
    body = upload(client, original, 'a/../<img onerror="x">.png').json()
    assert "/" not in body["filename"]
    assert "<" not in body["filename"]
    file = client.get(f"{API}/images/{body['id']}/file", params={"download": True})
    assert "\n" not in file.headers["content-disposition"]


def test_store_expiry_and_eviction(monkeypatch):
    now = [0.0]
    store = ImageStore(clock=lambda: now[0])
    image = load_png(png_bytes(noise()))
    first = store.add("1.png", image)
    now[0] = config.IMAGE_TTL_SECONDS - 1
    store.get(first.id)
    now[0] += config.IMAGE_TTL_SECONDS - 1
    assert store.get(first.id) is first
    now[0] += config.IMAGE_TTL_SECONDS + 1
    assert store.list() == []

    monkeypatch.setattr(config, "MAX_STORED_IMAGES", 2)
    a, b = store.add("a", image), store.add("b", image)
    store.get(a.id)
    c = store.add("c", image)
    assert {item.id for item in store.list()} == {a.id, c.id}
    monkeypatch.setattr(config, "MAX_STORE_BYTES", image.memory_bytes)
    d = store.add("d", image)
    assert [item.id for item in store.list()] == [d.id]
    assert b.id != c.id


def hide_message_part(client, image_id, content, **options):
    return client.post(
        f"{API}/images/{image_id}/embed",
        data={"payload_type": "text", **options},
        files={"file": ("message", content, "text/plain")},
    )


@pytest.mark.parametrize("message", ["one\ntwo", "one\r\ntwo\r", "\n"])
def test_messages_sent_as_a_file_part_keep_their_line_breaks(client, image_id, message):
    stego = hide_message_part(client, image_id, message.encode()).json()
    assert stego["embed"]["payload_bytes"] == len(message)
    result = client.post(f"{API}/images/{stego['id']}/extract", json={}).json()
    assert result["text"] == message
    assert result["filename"] is None


def test_bad_message_parts(client, image_id):
    assert_error(hide_message_part(client, image_id, b""), 422, "empty_message")
    assert_error(hide_message_part(client, image_id, b"\xff\xfe"), 422, "invalid_text")
    too_long = b"x" * (config.MAX_TEXT_BYTES + 1)
    assert_error(hide_message_part(client, image_id, too_long), 413, "payload_too_large")
    assert_error(hide_message_part(client, image_id, b"a", text="b"), 422, "empty_message")


def test_payload_from_another_version_can_still_be_examined(client):
    pixels = noise(200, 150)
    raw = bytearray(container.Header(PayloadType.TEXT, 7, 1, False, False, 5).pack())
    raw[4] = 3
    raw[60:] = struct.pack(">I", zlib.crc32(raw[:60]))
    lsb.write(pixels.reshape(-1), bytes(raw), 1, lsb.Placement(0, 512, None))
    image = upload(client, png_bytes(pixels)).json()["id"]
    detected = client.post(f"{API}/images/{image}/detect")
    assert detected.json() == {"status": "unsupported", "payloads": []}
    assert_error(client.post(f"{API}/images/{image}/extract", json={}), 422, "unsupported_version")


def test_analysis(client, image_id, original, monkeypatch):
    calls = []
    real = routes.analyze
    monkeypatch.setattr(routes, "analyze", lambda image: calls.append(1) or real(image))
    body = client.post(f"{API}/images/{image_id}/analyze").json()
    pixels = load_png(original).rgb
    assert "not proof" in body["notice"]
    assert (
        body["channels"][0]["histogram"]
        == np.bincount(pixels[:, :, 0].ravel(), minlength=256).tolist()
    )
    assert len(body["channels"][2]["planes"]) == 8
    assert body["detection"]["status"] == "none"
    assert [chunk["kind"] for chunk in body["metadata"]["chunks"]] == ["IHDR", "IDAT", "IEND"]
    # A report reuses the analysis the workspace already showed.
    client.post(f"{API}/reports", json={"image_id": image_id})
    assert client.post(f"{API}/images/{image_id}/analyze").json() == body
    assert calls == [1]


def pixels_of(response):
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "image/png"
    return np.asarray(Image.open(io.BytesIO(response.content)))


def test_views(client, image_id, original):
    pixels = load_png(original).rgb
    url = f"{API}/images/{image_id}/view"
    assert np.array_equal(pixels_of(client.get(url)), pixels)
    plane = pixels_of(client.get(url, params={"channel": "B", "plane": 3}))
    assert np.array_equal(plane, (pixels[:, :, 2] >> 3 & 1) * 255)
    assert_error(client.get(url, params={"channel": "Q"}), 422, "invalid_channels")
    assert_error(client.get(url, params={"plane": 8}), 422, "invalid_plane")
    assert client.get(url, params={"plane": "x"}).status_code == 422


def test_pixel_values(client, image_id, original):
    pixels = load_png(original).rgb
    url = f"{API}/images/{image_id}/pixels"
    body = client.get(url, params={"left": 190, "top": 10, "size": 16}).json()
    assert (body["width"], body["height"]) == (10, 16)
    assert body["rows"] == pixels[10:26, 190:206].tolist()
    assert_error(client.get(url, params={"left": 200, "top": 0}), 422, "outside_image")
    for bad in ({"left": -1, "top": 0}, {"left": 0, "top": 0, "size": 65}, {"left": 0}):
        assert client.get(url, params=bad).status_code == 422


def test_comparison(client, image_id):
    stego = hide(client, image_id, text="x" * 500, bits="2").json()
    pair = {"original_id": image_id, "suspect_id": stego["id"]}
    body = client.post(f"{API}/compare", json=pair).json()
    assert body == stego["embed"]["quality"]
    assert body["ssim"] < 1
    assert sum(body["changed_bits"]["R"][2:]) == 0
    marked = pixels_of(client.get(f"{API}/compare/view", params=pair))
    assert (marked == [255, 170, 40]).all(axis=2).sum() == body["changed_pixels"]
    amplified = pixels_of(client.get(f"{API}/compare/view", params={**pair, "mode": "amplified"}))
    assert amplified.max() == 255
    assert client.get(f"{API}/compare/view", params={**pair, "mode": "x"}).status_code == 422


def test_different_sizes_cannot_be_compared(client, image_id):
    other = upload(client, png_bytes(noise(20, 20))).json()["id"]
    pair = {"original_id": image_id, "suspect_id": other}
    assert_error(client.post(f"{API}/compare", json=pair), 422, "size_mismatch")
    for mode in ("changed", "amplified"):
        view = client.get(f"{API}/compare/view", params={**pair, "mode": mode})
        assert_error(view, 422, "size_mismatch")
    report = {"image_id": other, "original_id": image_id}
    assert_error(client.post(f"{API}/reports", json=report), 422, "size_mismatch")


@pytest.mark.parametrize(("kind", "media"), [("html", "text/html"), ("json", "application/json")])
def test_report_download(client, image_id, kind, media):
    stego = hide(client, image_id, text="a private note").json()
    response = client.post(
        f"{API}/reports",
        json={"image_id": stego["id"], "original_id": image_id, "format": kind},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith(media)
    assert response.headers["content-disposition"].startswith("attachment")
    assert response.headers["content-disposition"].endswith(f"cover-stego-report.{kind}")
    assert response.headers["cache-control"] == "no-store"
    assert stego["sha256"] in response.text
    assert "a private note" not in response.text


def test_analysis_routes_with_missing_images(client, image_id):
    assert_error(client.post(f"{API}/images/nope/analyze"), 404, "image_not_found")
    assert_error(client.get(f"{API}/images/nope/view"), 404, "image_not_found")
    assert_error(client.post(f"{API}/reports", json={"image_id": "nope"}), 404, "image_not_found")
    pair = {"original_id": image_id, "suspect_id": "nope"}
    assert_error(client.post(f"{API}/compare", json=pair), 404, "image_not_found")


def test_scripts_keep_their_type_when_the_system_registry_is_wrong(tmp_path):
    mimetypes.add_type("text/plain", ".js")
    assets = tmp_path / "dist" / "assets"
    assets.mkdir(parents=True)
    (tmp_path / "dist" / "index.html").write_text("app")
    (assets / "app.js").write_text("1")
    client = TestClient(create_app(tmp_path / "dist"), base_url="http://127.0.0.1:8000")
    response = client.get("/assets/app.js")
    assert response.headers["content-type"].startswith("text/javascript")


def test_private_images_stay_out_of_the_browser_cache(client, image_id):
    for path in ("view?plane=0", "file", "pixels?left=0&top=0"):
        response = client.get(f"{API}/images/{image_id}/{path}")
        assert response.headers["cache-control"] == "no-store"


def test_expired_images_are_removed_without_any_request(app, original, monkeypatch):
    monkeypatch.setattr(config, "CLEANUP_SECONDS", 0.01)
    monkeypatch.setattr(config, "IMAGE_TTL_SECONDS", 0.05)
    store = app.state.store
    with TestClient(app, base_url="http://127.0.0.1:8000"):
        store.add("a.png", load_png(original))
        assert len(store._items) == 1
        deadline = time.monotonic() + 5
        while store._items and time.monotonic() < deadline:
            time.sleep(0.02)
        assert not store._items


HOSTILE_TEXT = b'<img src=x onerror="alert(1)"> run this now'


def raw_image(client, data, channels=3):
    pixels = noise(80, 60, channels)
    samples = pixels[:, :, :3].reshape(-1)
    bits = np.unpackbits(np.frombuffer(data, dtype=np.uint8))
    samples[: len(bits)] = samples[: len(bits)] & 254 | bits
    pixels[:, :, :3] = samples.reshape(60, 80, 3)
    return upload(client, png_bytes(pixels), "odd name.png").json()["id"]


def test_raw_data_journey(client):
    image = raw_image(client, HOSTILE_TEXT + b"\0")
    (hit,) = client.post(f"/api/v1/images/{image}/raw/search").json()
    assert hit["layout"] == {
        "channels": "RGB",
        "planes": [0],
        "order": "rows",
        "first_bit": "highest",
        "end_marker": False,
        "skip_bits": 0,
    }
    assert (hit["content"]["kind"], hit["content"]["length"]) == ("text", len(HOSTILE_TEXT))

    options = {"layout": hit["layout"], "offset": hit["offset"]}
    preview = client.post(f"/api/v1/images/{image}/raw/preview", json=options).json()
    assert preview["capacity_bytes"] == preview["available_bytes"] == 80 * 60 * 3 // 8
    assert bytes.fromhex(preview["preview_hex"])[: len(HOSTILE_TEXT)] == HOSTILE_TEXT
    assert len(preview["preview_text"]) == 256
    assert preview["readable"].startswith(HOSTILE_TEXT.decode()[:20])
    assert preview["content"] == hit["content"]

    options["length"] = hit["content"]["length"]
    saved = client.post(f"/api/v1/images/{image}/raw/file", json=options)
    assert saved.content == HOSTILE_TEXT
    assert saved.headers["content-type"] == "application/octet-stream"
    assert saved.headers["content-disposition"] == "attachment; filename*=UTF-8''odd%20name-raw.bin"
    assert saved.headers["x-content-type-options"] == "nosniff"

    report = client.post("/api/v1/reports", json={"image_id": image, "format": "html"}).text
    assert "Readable data in the pixels" in report
    assert "<img src=x" not in report and "&lt;img src=x" in report
    figures = client.post("/api/v1/reports", json={"image_id": image, "format": "json"}).json()
    assert figures["layouts"][0]["result"] == f"readable text, {len(HOSTILE_TEXT)} bytes"
    analysis = client.post(f"/api/v1/images/{image}/analyze").json()
    assert analysis["layouts"] == [hit]
    assert [f["measured"] for f in analysis["findings"]] == [
        f["measured"] for f in figures["findings"]
    ]


@pytest.mark.parametrize(
    ("options", "code"),
    [
        ({"offset": -1}, "invalid_request"),
        ({"offset": 10**20}, "invalid_request"),
        ({"offset": 10**9}, "outside_layout"),
        ({"length": 0}, "invalid_request"),
        ({"length": 11 * 1024 * 1024}, "invalid_request"),
        ({"layout": {"channels": "RGBA"}}, "no_transparency"),
        ({"layout": {"channels": "RR"}}, "invalid_channels"),
        ({"layout": {"channels": "R" * 9}}, "invalid_request"),
        ({"layout": {"planes": [9]}}, "invalid_planes"),
        ({"layout": {"planes": [0] * 9}}, "invalid_request"),
        ({"layout": {"planes": []}}, "invalid_planes"),
        ({"layout": {"order": "spiral"}}, "invalid_request"),
        ({"layout": {"seed": "xyz"}}, "invalid_request"),
    ],
)
@pytest.mark.parametrize("action", ["preview", "file"])
def test_bad_raw_options(client, image_id, action, options, code):
    response = client.post(f"/api/v1/images/{image_id}/raw/{action}", json=options)
    assert_error(response, 422, code)


def test_transparency_and_palette_in_the_api(client):
    pixels = noise(80, 60, 4)
    image = upload(client, png_bytes(pixels)).json()["id"]
    view = client.get(f"/api/v1/images/{image}/view", params={"channel": "A", "plane": 0})
    assert np.array_equal(load_png(view.content).rgb[:, :, 0], (pixels[:, :, 3] & 1) * 255)
    block = client.get(
        f"/api/v1/images/{image}/pixels", params={"left": 5, "top": 6, "size": 4}
    ).json()
    assert block["alpha"] == pixels[6:10, 5:9, 3].tolist()
    analysis = client.post(f"/api/v1/images/{image}/analyze").json()
    assert sum(analysis["transparency"]["histogram"]) == 80 * 60
    assert analysis["pixel_note"] is None

    plain = upload(client, png_bytes(noise())).json()["id"]
    response = client.get(f"/api/v1/images/{plain}/view", params={"channel": "A"})
    assert_error(response, 422, "no_transparency")
    options = {"left": 0, "top": 0}
    assert client.get(f"/api/v1/images/{plain}/pixels", params=options).json()["alpha"] is None

    output = io.BytesIO()
    Image.fromarray(noise()).quantize(64).save(output, format="PNG")
    reduced = upload(client, output.getvalue()).json()["id"]
    analysis = client.post(f"/api/v1/images/{reduced}/analyze").json()
    assert "color palette" in analysis["pixel_note"]
    levels = {item["id"]: item["level"] for item in analysis["findings"]}
    started = client.post(
        "/api/v1/experiments",
        data={
            "image_id": reduced,
            "payload_type": "test_data",
            "payload_bytes": 9,
            "payload_seed": "00" * 8,
        },
    ).json()
    # The Playground gives the original the same verdict as the analysis.
    assert {f["id"]: f["level"] for f in started["findings"]}.items() <= levels.items()
    assert {f["level"] for f in started["findings"]} == {"no_result"}

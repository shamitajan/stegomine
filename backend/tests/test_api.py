import base64
import hashlib
import io
import logging
import tempfile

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
    assert stego["embed"]["settings"] == {"channels": "RB", "bits": 2, "placement": "scattered"}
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
        ({"encrypt": "true"}, "password_mismatch"),
        ({"password": PASSWORD}, "password_mismatch"),
        ({"encrypt": "true", "password": "short"}, "password_too_short"),
    ],
)
def test_bad_embed_options(client, image_id, options, code):
    assert_error(hide(client, image_id, text="hello", **options), 422, code)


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

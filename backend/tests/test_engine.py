import hashlib
import json
import struct
import zlib
from itertools import combinations, product
from pathlib import Path

import numpy as np
import pytest
from conftest import PASSWORD, noise
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

from stegomine.core.image import load_png
from stegomine.crypto import cipher
from stegomine.errors import StegomineError
from stegomine.stego import container, lsb
from stegomine.stego.container import Payload, PayloadType
from stegomine.stego.engine import (
    MAX_HEADERS,
    PLANE_SETS,
    EmbedSettings,
    capacity,
    detect,
    embed,
    extract,
)

CHANNEL_SETS = ["R", "G", "B", "RG", "RB", "GB", "RGB"]
MATRIX = list(product(CHANNEL_SETS, [1, 2, 3, 4], [False, True]))
EVERY_BYTE = bytes(range(256))
DATA = Path(__file__).parent / "data"
SEED = b"\0seed 1\xff"
OTHER_PLANES = [planes for planes in PLANE_SETS if planes != lsb.lowest(len(planes))]


def text(value):
    return Payload(PayloadType.TEXT, value.encode())


def file(content, name="data.bin"):
    return Payload(PayloadType.FILE, content, name)


def fails_with(code, action, *args, **kwargs):
    with pytest.raises(StegomineError) as error:
        action(*args, **kwargs)
    assert error.value.code == code
    return error.value


@pytest.fixture
def fast_kdf(monkeypatch):
    monkeypatch.setattr(cipher, "DEFAULT_KDF", cipher.KdfSettings(64, 1, 1))


@pytest.mark.parametrize(("channels", "bits", "scattered"), MATRIX)
@pytest.mark.parametrize("password", [None, PASSWORD])
def test_round_trip_matrix(cover, fast_kdf, channels, bits, scattered, password):
    settings = EmbedSettings(channels, bits, scattered)
    for payload in (text("Hidden: नमस्ते 🔐\0 end"), file(EVERY_BYTE, "all.bin"), file(b"")):
        stego = embed(cover, payload, settings, password)
        header, found = extract(stego, password)
        assert found == payload
        assert EmbedSettings.from_header(header) == settings
        assert header.encrypted == (password is not None)


@pytest.mark.parametrize(("channels", "bits", "scattered"), MATRIX)
def test_only_selected_bits_change(cover, channels, bits, scattered):
    before = cover.copy()
    settings = EmbedSettings(channels, bits, scattered)
    room = capacity(cover[:, :, 0].size, settings, encrypted=False, filename="f").maximum
    stego = embed(cover, file(b"\xa5" * room, "f"), settings)
    assert np.array_equal(cover, before)
    difference = cover ^ stego
    for index, name in enumerate("RGB"):
        allowed = (1 << bits) - 1 if name in channels else 0
        assert not (difference[:, :, index] & ~np.uint8(allowed)).any()


@pytest.mark.parametrize(("channels", "bits", "scattered"), MATRIX)
@pytest.mark.parametrize("password", [None, PASSWORD])
def test_exact_capacity_boundary(fast_kdf, channels, bits, scattered, password):
    cover = noise(41, 37)
    settings = EmbedSettings(channels, bits, scattered)
    room = capacity(41 * 37, settings, encrypted=password is not None, filename="f").maximum
    content = np.random.default_rng(1).bytes(room)
    assert extract(embed(cover, file(content, "f"), settings, password), password)[1].content == (
        content
    )
    error = fails_with(
        "capacity_exceeded", embed, cover, file(content + b"x", "f"), settings, password
    )
    assert error.details["maximum_bytes"] == room


def test_documented_capacity_example():
    assert capacity(1920 * 1080, EmbedSettings(), encrypted=False).maximum == 777_502
    assert capacity(1920 * 1080, EmbedSettings(), encrypted=True).maximum == 777_486


def test_tiny_images_report_zero_and_refuse_empty_payload():
    assert capacity(4, EmbedSettings(), encrypted=False).maximum == 0
    fails_with("capacity_exceeded", embed, noise(2, 2), file(b""), EmbedSettings())
    assert detect(noise(1, 1)).headers == ()


def test_payload_larger_than_one_chunk():
    cover = noise(1500, 1500)
    content = np.random.default_rng(2).bytes(lsb._CHUNK_BYTES + 12_345)
    for bits, scattered in product([2, 3], [False, True]):
        settings = EmbedSettings("RGB", bits, scattered)
        assert extract(embed(cover, file(content), settings))[1].content == content


def test_encryption_is_fresh_each_time(cover, fast_kdf):
    first = embed(cover, text("same"), EmbedSettings(), PASSWORD)
    second = embed(cover, text("same"), EmbedSettings(), PASSWORD)
    a, b = detect(first).headers[0], detect(second).headers[0]
    assert a.salt != b.salt
    assert a.nonce != b.nonce
    assert not np.array_equal(first, second)


def test_real_key_settings_round_trip(cover):
    stego = embed(cover, text("real"), EmbedSettings(), PASSWORD)
    assert detect(stego).headers[0].kdf == cipher.KdfSettings(65536, 3, 4)
    assert extract(stego, PASSWORD)[1].content == b"real"


def test_wrong_and_missing_password(cover, fast_kdf):
    stego = embed(cover, text("secret"), EmbedSettings(), PASSWORD)
    fails_with("wrong_password_or_tampered", extract, stego, "wrong password")
    fails_with("password_required", extract, stego)
    fails_with("password_required", extract, stego, "")


def test_encrypted_body_hides_filename_and_content(cover, fast_kdf):
    stego = embed(cover, file(b"PLAINTEXT-MARKER", "secret-name.txt"), EmbedSettings(), PASSWORD)
    raw = np.packbits(stego.reshape(-1) & 1).tobytes()
    assert b"PLAINTEXT-MARKER" not in raw
    assert b"secret-name" not in raw


@pytest.mark.parametrize("password", [None, PASSWORD])
def test_changing_any_stored_byte_is_refused(cover, fast_kdf, password):
    stego = embed(cover, file(b"important", "a.txt"), EmbedSettings(), password)
    total = 64 + detect(stego).headers[0].body_length + 32
    for position in range(total):
        damaged = stego.copy()
        damaged.reshape(-1)[position * 8 + 3] ^= 1
        expected = "no_payload_found" if position < 4 else "payload_corrupted"
        fails_with(expected, extract, damaged, password)


def test_tampering_with_recalculated_digest_is_still_refused(cover, fast_kdf):
    stego = embed(cover, text("signed"), EmbedSettings(), PASSWORD)
    header = detect(stego).headers[0]
    samples = stego.reshape(-1)
    region = lsb.Placement(512, len(samples) - 512, None)
    body = bytearray(lsb.read(samples, header.body_length, 1, region))
    body[0] ^= 1
    digest = hashlib.sha256(header.pack() + body).digest()
    lsb.write(samples, bytes(body) + digest, 1, region)
    fails_with("wrong_password_or_tampered", extract, stego, PASSWORD)


HEADER = container.Header(PayloadType.TEXT, 7, 1, False, False, 10)


@pytest.mark.parametrize(
    ("offset", "value"),
    [
        (5, b"\x80"),
        (5, b"\x01"),
        (6, b"\x03"),
        (7, b"\x00"),
        (7, b"\x08"),
        (8, b"\x00"),
        (8, b"\x05"),
        (9, b"\x01"),
        (10, b"\x01"),
        (10, b"\x02"),
        (10, b"\x00\x01"),
        (12, b"\x00\x00\x00\x01"),
        (12, b"\xff\xff\xff\xff"),
        (16, b"\x01"),
        (24, b"\x01"),
        (32, b"\x01"),
        (48, b"\x01"),
    ],
)
def test_invalid_fields_with_valid_checksum_are_refused(cover, offset, value):
    raw = bytearray(HEADER.pack())
    raw[offset : offset + len(value)] = value
    raw[60:] = struct.pack(">I", zlib.crc32(raw[:60]))
    stego = cover.copy()
    lsb.write(stego.reshape(-1), bytes(raw), 1, lsb.Placement(0, 512, None))
    fails_with("payload_corrupted", extract, stego)


def test_unknown_version_is_named(cover):
    raw = bytearray(HEADER.pack())
    raw[4] = 3
    raw[60:] = struct.pack(">I", zlib.crc32(raw[:60]))
    stego = cover.copy()
    lsb.write(stego.reshape(-1), bytes(raw), 1, lsb.Placement(0, 512, None))
    fails_with("unsupported_version", extract, stego)


def test_hostile_kdf_settings_never_reach_key_derivation(cover, monkeypatch):
    hostile = container.Header(
        PayloadType.TEXT, 7, 1, True, False, 20, kdf=cipher.KdfSettings(2**32 - 1, 255, 255)
    )
    stego = cover.copy()
    lsb.write(stego.reshape(-1), hostile.pack(), 1, lsb.Placement(0, 512, None))
    monkeypatch.setattr(cipher, "derive_key", lambda *_: pytest.fail("key derivation ran"))
    fails_with("payload_corrupted", extract, stego, PASSWORD)


def test_ordinary_images_have_no_payload():
    images = [noise(seed=seed) for seed in range(50)]
    images += [np.full((40, 40, 3), value, dtype=np.uint8) for value in (0, 127, 255)]
    gradient = np.tile(np.arange(256, dtype=np.uint8)[None, :, None], (64, 1, 3))
    for image in [*images, gradient]:
        found = detect(image)
        assert found.headers == ()
        assert not found.damaged


def test_two_payloads_in_separate_channels_are_both_found(cover):
    stego = embed(cover, text("red"), EmbedSettings("R"))
    stego = embed(stego, text("blue"), EmbedSettings("B"))
    found = {extract(stego, index=i)[1].content for i in range(len(detect(stego).headers))}
    assert found == {b"red", b"blue"}


def test_recovered_filename_is_cleaned(cover, monkeypatch):
    monkeypatch.setattr("stegomine.stego.engine.safe_filename", lambda name: name)
    stego = embed(cover, file(b"x", "../../evil\n.sh"), EmbedSettings())
    assert extract(stego)[1].filename == "evil.sh"


@pytest.mark.parametrize("size", [1, 2, 3, 10, 97, 1000, 4096, 12_345])
def test_scatter_visits_every_sample_once(size):
    for seed in (bytes(8), b"12345678", b"\xff" * 8):
        order = lsb.Placement(0, size, seed).select(0, size)
        assert sorted(order.tolist()) == list(range(size))


@pytest.mark.parametrize(
    "settings", [("", 1), ("BGR", 1), ("RGBA", 1), ("RR", 1), ("R", 0), ("R", 5)]
)
def test_invalid_settings(settings):
    with pytest.raises(StegomineError):
        EmbedSettings(*settings)


def test_payload_built_by_hand_from_the_specification():
    """Decode a container assembled without any of the engine's own packing code."""
    salt, nonce, seed = b"S" * 16, b"N" * 12, b"seed-123"
    envelope = b"\x00\x05a.txt" + b"from the spec"
    fields = b"SGMN" + bytes([1, 0b11, 2, 0b101, 2, 1]) + b"\0\0"
    fields += struct.pack(">I", len(envelope) + 16) + seed
    fields += struct.pack(">IBBH", 64, 1, 1, 0) + salt + nonce
    header = fields + struct.pack(">I", zlib.crc32(fields))
    key = Argon2id(salt=salt, length=32, iterations=1, lanes=1, memory_cost=64).derive(
        PASSWORD.encode()
    )
    body = AESGCM(key).encrypt(nonce, envelope, header)
    sealed = body + hashlib.sha256(header + body).digest()

    image = noise(40, 40)
    samples = [int(v) for pixel in image.reshape(-1, 3).tolist() for v in (pixel[0], pixel[2])]
    header_samples, region = 256, len(samples) - 256
    digest = hashlib.sha256(b"stegomine-scatter-v1" + seed).digest()
    step = region // 4 + int.from_bytes(digest[:8], "big") % (region // 2)
    while np.gcd(step, region) != 1:
        step += 1
    offset = int.from_bytes(digest[8:16], "big") % region

    def pairs(data):
        bits = "".join(f"{byte:08b}" for byte in data)
        return [int(bits[i : i + 2], 2) for i in range(0, len(bits), 2)]

    for i, value in enumerate(pairs(header)):
        samples[i] = samples[i] & 0xFC | value
    for i, value in enumerate(pairs(sealed)):
        where = header_samples + (step * i + offset) % region
        samples[where] = samples[where] & 0xFC | value
    stego = image.reshape(-1, 3).copy()
    stego[:, 0], stego[:, 2] = samples[0::2], samples[1::2]

    found = extract(stego.reshape(image.shape), PASSWORD)[1]
    assert found == Payload(PayloadType.FILE, b"from the spec", "a.txt")


def stable_cover():
    """The cover used to make the files in tests/data. It never depends on a library version."""
    raw = hashlib.shake_256(b"stegomine-test-cover").digest(48 * 32 * 3)
    return np.frombuffer(raw, np.uint8).reshape(32, 48, 3)


@pytest.mark.parametrize(
    ("name", "payload", "password"),
    [
        ("message", text("Written by 1.0.0 ✓"), None),
        ("scattered", file(EVERY_BYTE, "all.bin"), None),
        ("encrypted", file(EVERY_BYTE, "all.bin"), PASSWORD),
    ],
)
def test_images_made_by_version_1_0_0_still_open(name, payload, password):
    image = load_png((DATA / f"{name}-1.0.0.png").read_bytes())
    header, found = extract(image.rgb, password)
    assert found == payload
    assert header.version == 1


@pytest.mark.parametrize(("channels", "bits", "scattered"), MATRIX)
def test_current_settings_give_the_same_pixels_as_1_0_0(channels, bits, scattered):
    expected = json.loads((DATA / "pixels-1.0.0.json").read_text())
    seed = hashlib.shake_256(b"stegomine-test-seed").digest(8) if scattered else None
    message = text("Written by 1.0.0")
    for settings in (
        EmbedSettings(channels, bits, scattered),
        EmbedSettings(channels, scattered=scattered, planes=tuple(range(bits))),
    ):
        stego = embed(stable_cover(), message, settings, seed=seed)
        name = f"{channels} {bits} {'scattered' if scattered else 'sequential'}"
        assert hashlib.sha256(stego.tobytes()).hexdigest() == expected[name]


def test_plane_sets():
    every = {planes for n in range(1, 5) for planes in combinations(range(7, -1, -1), n)}
    assert set(PLANE_SETS) == every
    assert len(PLANE_SETS) == len(every) == 162
    assert MAX_HEADERS == 1134


@pytest.mark.parametrize("planes", OTHER_PLANES)
def test_chosen_planes_round_trip_and_leave_other_bits_alone(planes):
    cover = noise(41, 37)
    allowed = sum(1 << plane for plane in planes)
    for channels, scattered in (("RGB", False), ("RB", True), ("G", True)):
        settings = EmbedSettings(channels, scattered=scattered, planes=planes)
        assert settings.bits == len(planes)
        room = capacity(41 * 37, settings, encrypted=False, filename="f").maximum
        content = np.random.default_rng(1).bytes(room)
        stego = embed(cover, file(content, "f"), settings)
        difference = cover ^ stego
        for index, name in enumerate("RGB"):
            assert not (
                difference[:, :, index] & (255 & ~(allowed if name in channels else 0))
            ).any()
        found = detect(stego)
        assert len(found.headers) == 1
        assert not found.damaged
        assert found.headers[0].version == 2
        assert EmbedSettings.from_header(found.headers[0]) == settings
        assert extract(stego)[1].content == content
        fails_with("capacity_exceeded", embed, cover, file(content + b"x", "f"), settings)


def test_chosen_planes_with_a_password_and_several_chunks(fast_kdf):
    settings = EmbedSettings("RGB", scattered=True, planes=(5, 3, 0))
    content = np.random.default_rng(2).bytes(lsb._CHUNK_BYTES + 12_345)
    stego = embed(noise(1500, 1500), file(content), settings, PASSWORD)
    assert extract(stego, PASSWORD)[1].content == content
    fails_with("wrong_password_or_tampered", extract, stego, "wrong password")


def test_any_change_to_a_planes_header_is_noticed(cover):
    stego = embed(cover, text("x"), EmbedSettings(planes=(3,)))
    for position in range(512):
        damaged = stego.copy()
        damaged.reshape(-1)[position] ^= 1 << 3
        expected = "no_payload_found" if position < 32 else "payload_corrupted"
        fails_with(expected, extract, damaged)


@pytest.mark.parametrize(
    ("bits", "mask"),
    [(1, 0), (1, 0b1), (2, 0b11), (1, 0b110), (2, 0b10), (4, 0b11111)],
)
def test_planes_header_must_be_consistent(bits, mask):
    raw = bytearray(container.Header(PayloadType.TEXT, 7, bits, False, False, 10).pack())
    raw[4], raw[10] = 2, mask
    raw[60:] = struct.pack(">I", zlib.crc32(raw[:60]))
    with pytest.raises(container.HeaderDamaged):
        container.Header.unpack(bytes(raw))


def test_header_must_name_the_planes_it_was_found_in(cover):
    raw = container.Header(PayloadType.TEXT, 7, 1, False, False, 10, plane_mask=0b100).pack()
    lsb.write(cover.reshape(-1), raw, (4,), lsb.Placement(0, 512, None))
    fails_with("payload_corrupted", extract, cover)


def test_two_payloads_in_separate_planes_are_both_found(cover):
    stego = embed(cover, text("lowest"), EmbedSettings())
    stego = embed(stego, text("higher"), EmbedSettings(planes=(6, 2)))
    assert [extract(stego, index=i)[1].content for i in range(2)] == [b"lowest", b"higher"]


@pytest.mark.parametrize("planes", [(), (8,), (-1,), (1, 1), (4, 3, 2, 1, 0)])
def test_invalid_planes(planes):
    with pytest.raises(StegomineError) as error:
        EmbedSettings(planes=planes)
    assert error.value.code == "invalid_planes"


def test_plane_order_does_not_matter():
    assert EmbedSettings(planes=(0, 5, 2)) == EmbedSettings(planes=(5, 2, 0))
    assert EmbedSettings(planes=(0, 1)) == EmbedSettings(bits=2)


def test_the_same_seed_repeats_the_image(cover):
    settings = EmbedSettings("RGB", 1, True)
    first, second = (embed(cover, text("same"), settings, seed=SEED) for _ in range(2))
    assert np.array_equal(first, second)
    assert detect(first).headers[0].seed == SEED
    other = embed(cover, text("same"), settings, seed=bytes(8))
    assert not np.array_equal(first, other)
    assert extract(other)[1].content == b"same"


def test_a_chosen_seed_never_fixes_the_salt_or_nonce(cover, fast_kdf):
    settings = EmbedSettings("RGB", 1, True)
    first, second = (
        detect(embed(cover, text("same"), settings, PASSWORD, seed=SEED)).headers[0]
        for _ in range(2)
    )
    assert first.seed == second.seed == SEED
    assert first.salt != second.salt
    assert first.nonce != second.nonce


@pytest.mark.parametrize(("seed", "scattered"), [(b"short", True), (b"x" * 9, True), (SEED, False)])
def test_invalid_seeds(cover, seed, scattered):
    fails_with(
        "invalid_seed", embed, cover, text("x"), EmbedSettings("RGB", 1, scattered), seed=seed
    )


@pytest.mark.parametrize("planes", [(0,), (3,), (7, 5, 2, 0)])
def test_damaged_images_never_crash(planes):
    """Random bit errors in the header or body are reported, and never recovered as valid data."""
    choose = np.random.default_rng(5)
    payload = file(b"content" * 20, "a.bin")
    settings = EmbedSettings("RGB", scattered=True, planes=planes)
    stego = embed(stable_cover().repeat(2, 0).repeat(2, 1), payload, settings)
    for _ in range(300):
        damaged = stego.copy()
        samples = damaged.reshape(-1)
        # Half of the errors go where the 64-byte header is.
        reach = choose.choice([512 // len(planes), samples.size])
        for place in choose.integers(0, reach, choose.integers(1, 6)):
            samples[place] ^= 1 << int(choose.choice(planes))
        detect(damaged)
        try:
            assert extract(damaged)[1] == payload
        except StegomineError:
            pass

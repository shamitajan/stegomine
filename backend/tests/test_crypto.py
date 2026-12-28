import pytest
from conftest import PASSWORD
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

from stegomine.crypto import cipher
from stegomine.errors import StegomineError

FAST = cipher.KdfSettings(memory_kib=64, passes=1, lanes=1)
CONTEXT = {"salt": b"s" * 16, "nonce": b"n" * 12, "associated_data": b"header", "settings": FAST}


def test_argon2id_matches_rfc_9106_vector():
    tag = Argon2id(
        salt=b"\x02" * 16,
        length=32,
        iterations=3,
        lanes=4,
        memory_cost=32,
        ad=b"\x04" * 12,
        secret=b"\x03" * 8,
    ).derive(b"\x01" * 32)
    assert tag.hex() == "0d640df58d78766c08c037a34a8b53c9d01ef0452d75b65eb52520e96b01e659"


def test_aes_256_gcm_matches_nist_vector():
    """Test case 16 of the GCM specification."""
    key = bytes.fromhex("feffe9928665731c6d6a8f9467308308" * 2)
    plaintext = bytes.fromhex(
        "d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a72"
        "1c3c0c95956809532fcf0e2449a6b525b16aedf5aa0de657ba637b39"
    )
    associated = bytes.fromhex("feedfacedeadbeeffeedfacedeadbeefabaddad2")
    sealed = AESGCM(key).encrypt(bytes.fromhex("cafebabefacedbaddecaf888"), plaintext, associated)
    assert sealed[-16:].hex() == "76fc6ece0f4e1768cddf8853bb2d551b"


def test_default_settings_are_the_rfc_recommendation():
    assert cipher.DEFAULT_KDF == cipher.KdfSettings(memory_kib=65536, passes=3, lanes=4)
    assert cipher.DEFAULT_KDF.is_acceptable()


def test_round_trip_and_tag():
    sealed = cipher.encrypt(b"secret", PASSWORD, **CONTEXT)
    assert len(sealed) == 6 + cipher.TAG_BYTES
    assert cipher.decrypt(sealed, PASSWORD, **CONTEXT) == b"secret"


@pytest.mark.parametrize("change", ["ciphertext", "tag", "header", "nonce", "salt", "password"])
def test_any_change_is_refused(change):
    sealed = bytearray(cipher.encrypt(b"secret", PASSWORD, **CONTEXT))
    context, password = dict(CONTEXT), PASSWORD
    if change == "ciphertext":
        sealed[0] ^= 1
    elif change == "tag":
        sealed[-1] ^= 1
    elif change == "header":
        context["associated_data"] = b"Header"
    elif change == "password":
        password = PASSWORD + "!"
    else:
        context[change] = b"x" * len(context[change])
    with pytest.raises(StegomineError) as error:
        cipher.decrypt(bytes(sealed), password, **context)
    assert error.value.code == "wrong_password_or_tampered"
    assert password not in str(error.value)


def test_equivalent_unicode_passwords_match():
    sealed = cipher.encrypt(b"x", "caf\u00e9 caf\u00e9", **CONTEXT)
    assert cipher.decrypt(sealed, "cafe\u0301 cafe\u0301", **CONTEXT) == b"x"


@pytest.mark.parametrize(
    "settings", [(2**32 - 1, 3, 4), (65536, 200, 4), (65536, 3, 200), (8, 1, 4), (65536, 0, 4)]
)
def test_hostile_kdf_settings_are_rejected(settings):
    assert not cipher.KdfSettings(*settings).is_acceptable()


@pytest.mark.parametrize("password", ["", "short", "x" * 2000])
def test_new_password_limits(password):
    with pytest.raises(StegomineError):
        cipher.check_new_password(password)

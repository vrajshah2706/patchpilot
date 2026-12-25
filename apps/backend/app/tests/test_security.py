import time
import uuid

import jwt

from app.config import get_settings
from app.core.security import create_session_token, decode_session_token


def test_round_trip():
    user_id = uuid.uuid4()
    assert decode_session_token(create_session_token(user_id)) == user_id


def test_expired_token_is_rejected():
    token = create_session_token(uuid.uuid4(), now=1_000_000)  # issued in 1970
    assert decode_session_token(token) is None


def test_token_signed_with_another_key_is_rejected():
    claims = {"sub": str(uuid.uuid4()), "exp": int(time.time()) + 600}
    forged = jwt.encode(
        claims, "some-other-key-that-is-long-enough-123", algorithm="HS256"
    )
    assert decode_session_token(forged) is None


def test_tampered_signature_is_rejected():
    token = create_session_token(uuid.uuid4())
    head, payload, signature = token.split(".")
    flipped = "A" if signature[10] != "A" else "B"
    tampered = ".".join([head, payload, signature[:10] + flipped + signature[11:]])
    assert decode_session_token(tampered) is None


def test_alg_none_token_is_rejected():
    claims = {"sub": str(uuid.uuid4()), "exp": int(time.time()) + 600}
    unsigned = jwt.encode(claims, "", algorithm="none")
    assert decode_session_token(unsigned) is None


def test_garbage_is_rejected():
    assert decode_session_token("not-a-jwt") is None


def test_valid_signature_without_exp_is_rejected():
    key = get_settings().secret_key.get_secret_value()
    token = jwt.encode({"sub": str(uuid.uuid4())}, key, algorithm="HS256")
    assert decode_session_token(token) is None  # `require` demands an expiry

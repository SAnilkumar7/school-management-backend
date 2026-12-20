import pytest
from core.security import hash_password, verify_password, hash_otp, create_access_token, decode_access_token

def test_argon2id_password_hashing():
    plain = "SuperStrongPassword#2026!"
    hashed = hash_password(plain)

    assert hashed != plain
    assert hashed.startswith("$argon2id$")
    assert verify_password(plain, hashed) is True
    assert verify_password("WrongPassword123", hashed) is False

def test_otp_sha256_hashing():
    otp = "582914"
    otp_hash = hash_otp(otp)

    assert len(otp_hash) == 64
    assert hash_otp(otp) == otp_hash
    assert hash_otp("123456") != otp_hash

def test_jwt_access_token_creation_and_expiration():
    token = create_access_token(subject="user-uuid-123", role="ADMIN")
    payload = decode_access_token(token)

    assert payload is not None
    assert payload["sub"] == "user-uuid-123"
    assert payload["role"] == "ADMIN"
    assert "exp" in payload

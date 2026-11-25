import jwt
import pytest

from app import services
from app.common.security import decode_token

SECRET = "test-secret-that-is-at-least-32-bytes-long"


def test_password_hash_roundtrip():
    hashed = services.hash_password("s3cret-pass", rounds=4)
    assert hashed != "s3cret-pass"
    assert services.verify_password("s3cret-pass", hashed)
    assert not services.verify_password("wrong-pass", hashed)


def test_verify_password_handles_garbage_hash():
    assert services.verify_password("anything", "not-a-bcrypt-hash") is False


def test_register_lowercases_email_and_rejects_duplicates(db):
    user = services.register_user(db, "Alice@Example.com", "password123", "Alice", rounds=4)
    assert user.email == "alice@example.com"
    assert user.role == "customer"
    with pytest.raises(services.EmailAlreadyRegistered):
        services.register_user(db, "alice@example.com", "password123", None, rounds=4)


def test_authenticate_rejects_bad_password(db):
    services.register_user(db, "bob@example.com", "password123", None, rounds=4)
    assert services.authenticate(db, "BOB@example.com", "password123").email == "bob@example.com"
    with pytest.raises(services.InvalidCredentials):
        services.authenticate(db, "bob@example.com", "nope-nope")
    with pytest.raises(services.InvalidCredentials):
        services.authenticate(db, "ghost@example.com", "password123")


def test_access_token_contains_identity_claims(db):
    user = services.register_user(db, "carol@example.com", "password123", None, role="admin", rounds=4)
    token = services.create_access_token(user, SECRET, 5)
    claims = jwt.decode(token, SECRET, algorithms=["HS256"])
    assert claims["sub"] == str(user.id)
    assert claims["role"] == "admin"
    current = decode_token(token, SECRET)
    assert current.is_admin and current.email == "carol@example.com"


def test_token_signed_with_other_secret_is_rejected(db):
    user = services.register_user(db, "dave@example.com", "password123", None, rounds=4)
    token = services.create_access_token(user, "another-secret-that-is-32-bytes-long!!", 5)
    with pytest.raises(Exception) as exc:
        decode_token(token, SECRET)
    assert getattr(exc.value, "status_code", None) == 401

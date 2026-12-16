import pytest
from fastapi import HTTPException
from jose import jwt
import time

import auth
from auth import require_role


def test_require_role_allows_matching_role():
    dep = require_role("owner")
    assert dep({"role": "owner"})["role"] == "owner"


def test_require_role_blocks_wrong_role():
    dep = require_role("owner")
    with pytest.raises(HTTPException):
        dep({"role": "viewer"})


def test_require_role_allows_admin_when_configured():
    dep = require_role("owner", "admin")
    assert dep({"role": "admin"})["role"] == "admin"


def test_demo_access_requires_explicit_opt_in(monkeypatch):
    monkeypatch.delenv("ENV", raising=False)
    monkeypatch.delenv("SUPABASE_JWT_SECRET", raising=False)
    monkeypatch.delenv("ALLOW_DEV_AUTH", raising=False)
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(None)
    assert exc.value.status_code == 401

    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("ALLOW_DEV_AUTH", "true")
    monkeypatch.setattr(auth, "get_default_user", lambda: {"user_id": "demo"})
    assert auth.get_current_user("Bearer local-dev-token")["user_id"] == "demo"
    with pytest.raises(HTTPException):
        auth.get_current_user("Bearer arbitrary-token")


def test_production_accepts_only_valid_supabase_claims(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "test-secret")
    monkeypatch.setattr(auth, "get_user_by_email", lambda email: {"email": email, "user_id": "u1"})
    claims = {"sub": "u1", "email": "user@example.com", "aud": "authenticated",
              "iss": "https://example.supabase.co/auth/v1", "exp": int(time.time()) + 300}
    def token(**changes):
        return "Bearer " + jwt.encode({**claims, **changes}, "test-secret", algorithm="HS256")

    assert auth.get_current_user(token())["user_id"] == "u1"
    for invalid in ({"aud": "other"}, {"iss": "https://wrong.example/auth/v1"}, {"exp": 1}):
        with pytest.raises(HTTPException) as exc:
            auth.get_current_user(token(**invalid))
        assert exc.value.status_code == 401


def test_production_rejects_missing_identity_or_expiry(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "test-secret")
    claims = {"email": "user@example.com", "aud": "authenticated", "iss": "https://example.supabase.co/auth/v1"}
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user("Bearer " + jwt.encode(claims, "test-secret", algorithm="HS256"))
    assert exc.value.status_code == 401

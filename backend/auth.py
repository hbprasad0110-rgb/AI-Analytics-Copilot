from __future__ import annotations

import os

from fastapi import Depends, Header, HTTPException

from db import get_default_user, get_user_by_email

try:
    from jose import jwt
except Exception:  # pragma: no cover - optional until auth deps are installed
    jwt = None


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    """
    Validate a Supabase JWT when configured.

    The local demo identity requires an explicit development-only opt-in.
    """
    jwt_secret = os.getenv("SUPABASE_JWT_SECRET")
    demo_enabled = (
        os.getenv("ENV", "").strip().lower() == "development"
        and os.getenv("ALLOW_DEV_AUTH", "false").lower() == "true"
        and not jwt_secret
    )
    if not authorization:
        if demo_enabled:
            user = get_default_user()
            if user:
                return dict(user)
        raise HTTPException(status_code=401, detail="Missing Authorization header")

    if not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Invalid Authorization header")

    token = authorization.split(" ", 1)[1].strip()
    if not jwt_secret or jwt is None:
        if demo_enabled and token == "local-dev-token":
            user = get_default_user()
            if user:
                return dict(user)
        raise HTTPException(status_code=500, detail="Supabase JWT validation is not configured")

    supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    if not supabase_url:
        raise HTTPException(status_code=500, detail="Supabase JWT issuer is not configured")
    try:
        payload = jwt.decode(
            token,
            jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
            issuer=f"{supabase_url}/auth/v1",
            options={"require_exp": True, "require_sub": True},
        )
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc

    email = payload.get("email")
    if not email:
        raise HTTPException(status_code=401, detail="Token is missing email")

    user = get_user_by_email(email)
    if not user:
        raise HTTPException(status_code=403, detail="User is not a member of this workspace")
    return dict(user)


def require_role(*roles: str):
    allowed = set(roles)

    def dependency(user: dict = Depends(get_current_user)) -> dict:
        if user.get("role") not in allowed:
            raise HTTPException(status_code=403, detail="Insufficient role")
        return user

    return dependency

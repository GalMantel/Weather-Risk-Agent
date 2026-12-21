"""Minimal POC auth: two demo accounts from settings and HMAC-SHA256 signed bearer tokens.

Token format: base64url(json{sub, role, exp}) + "." + base64url(hmac_sha256(secret, payload)).
No third-party dependency; good enough to gate admin endpoints in a demo, not a substitute
for a real identity provider.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Literal

from fastapi import Depends, Request

from app.api.errors import ApiError
from app.config import Settings

Role = Literal["user", "admin"]


@dataclass(frozen=True)
class User:
    username: str
    role: Role

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def display_name(self) -> str:
        return "Administrator" if self.is_admin else self.username.replace(".", " ").title()


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _sign(secret: str, payload: str) -> str:
    return _b64(hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest())


def _eq(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def verify_credentials(settings: Settings, username: str, password: str) -> User | None:
    accounts: list[tuple[str, str, Role]] = [
        (settings.admin_user, settings.admin_password, "admin"),
        (settings.demo_user, settings.demo_user_password, "user"),
    ]
    found: User | None = None
    for name, pw, role in accounts:
        # Evaluate every account so timing does not reveal which username exists.
        if name and pw and _eq(username, name) & _eq(password, pw):
            found = User(name, role)
    return found


def issue_token(settings: Settings, user: User, now: float | None = None) -> str:
    exp = int((now or time.time()) + settings.auth_token_ttl_h * 3600)
    payload = _b64(json.dumps({"sub": user.username, "role": user.role, "exp": exp}).encode())
    return f"{payload}.{_sign(settings.auth_secret, payload)}"


def decode_token(settings: Settings, token: str, now: float | None = None) -> User | None:
    try:
        payload, sig = token.split(".", 1)
        if not _eq(sig, _sign(settings.auth_secret, payload)):
            return None
        data = json.loads(_unb64(payload))
        if data["exp"] < (now or time.time()) or data["role"] not in ("user", "admin"):
            return None
        return User(str(data["sub"]), data["role"])
    except (ValueError, KeyError, TypeError):
        return None


def current_user(request: Request) -> User:
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    user = decode_token(request.app.state.settings, token.strip()) if scheme.lower() == "bearer" else None
    if user is None:
        raise ApiError(401, "unauthorized", "Sign in to continue.")
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if not user.is_admin:
        raise ApiError(403, "forbidden", "Admin access required.")
    return user

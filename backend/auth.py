# -*- coding: utf-8 -*-
"""Owner-only auth for the Nails Keta admin — stdlib only.

One account, credentials from .env, HMAC-signed expiring token in an
httpOnly cookie. No third-party identity, by design.
"""
import hashlib
import hmac
import logging
import os
import secrets
import time

from fastapi import HTTPException, Request, Response

log = logging.getLogger("nails-keta")

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "changeme")
SESSION_SECRET = os.environ.get("SESSION_SECRET", "")
if not SESSION_SECRET:
    SESSION_SECRET = secrets.token_hex(32)
    log.warning("SESSION_SECRET not set — sessions reset on every restart")
if ADMIN_PASSWORD == "changeme":
    log.warning("ADMIN_PASSWORD is the default 'changeme' — fine locally, change in production")

COOKIE_NAME = "nk_admin"
SESSION_TTL = 7 * 24 * 3600  # 7 days
SECURE_COOKIE = os.environ.get("APP_ENV", "development") == "production"

# naive in-memory login rate limit: ip -> [attempt timestamps]
_attempts: dict[str, list[float]] = {}
MAX_ATTEMPTS = 10
WINDOW = 15 * 60


def _sign(payload: str) -> str:
    return hmac.new(SESSION_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()


def check_login(request: Request, username: str, password: str) -> bool:
    ip = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "?")
    nowt = time.time()
    recent = [t for t in _attempts.get(ip, []) if nowt - t < WINDOW]
    if len(recent) >= MAX_ATTEMPTS:
        raise HTTPException(status_code=429, detail="Shumë përpjekje — provoni më vonë")
    recent.append(nowt)
    _attempts[ip] = recent
    ok_user = secrets.compare_digest(username.encode(), ADMIN_USERNAME.encode())
    ok_pass = secrets.compare_digest(password.encode(), ADMIN_PASSWORD.encode())
    return ok_user and ok_pass


def set_session(response: Response) -> None:
    expires = int(time.time()) + SESSION_TTL
    payload = str(expires)
    token = payload + "." + _sign(payload)
    response.set_cookie(
        COOKIE_NAME, token, max_age=SESSION_TTL, httponly=True,
        samesite="lax", secure=SECURE_COOKIE, path="/",
    )


def clear_session(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")


def is_authed(request: Request) -> bool:
    token = request.cookies.get(COOKIE_NAME, "")
    if "." not in token:
        return False
    payload, sig = token.rsplit(".", 1)
    if not hmac.compare_digest(sig, _sign(payload)):
        return False
    try:
        return int(payload) > time.time()
    except ValueError:
        return False


def require_admin(request: Request) -> None:
    if not is_authed(request):
        raise HTTPException(status_code=401, detail="Kërkohet hyrja")

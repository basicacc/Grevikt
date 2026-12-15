"""HttpOnly session cookies.

The access and refresh JWTs used to live in localStorage, where any script that
managed to run — an XSS, a malicious browser extension, a pasted snippet — could
read them and keep them forever. They now travel in cookies the JavaScript in the
page cannot see.

Design notes, because the details matter:

* Two cookies so the two lifetimes stay separate, exactly as they were in
  localStorage. The access cookie is short lived, the refresh cookie is not.
* ``SameSite=Strict``. The panel is a single origin; nothing legitimate arrives
  from another site, so a cross-site request simply will not carry the cookie.
  That is the CSRF defence, and it is why no CSRF token dance is needed. Cookies
  are only ever *set* on ``/api/auth/*``, so a cross-site POST still cannot
  overwrite them.
* ``Path=/`` so images and downloads opened as a browser URL are authenticated
  too. They already accept ``?token=`` for WebSockets and media; see mediaUrl().
* Secure flag follows the scheme the panel is actually served on. Cloudflare
  terminates TLS for the public host; a plain-HTTP run behind a
  TLS-terminating proxy arrives here as TLS, so the flag stays on where it counts.
  Override with ``GREVIKT_COOKIE_SECURE=0|1`` if that guess is ever wrong.
* When we clear a cookie we use a distinct value on *every* attribute, otherwise
  browsers that scope by attribute (path, SameSite, secure) keep the old one.
"""

from __future__ import annotations

import os

from fastapi import Request
from fastapi.responses import Response

ACCESS_COOKIE = "grevikt_sid"
REFRESH_COOKIE = "grevikt_rid"

# Requests that must never refresh the access cookie, otherwise a short-lived
# session could be renewed by polling in the background.
_NO_REFRESH_ON = ("/api/auth/logout", "/api/auth/refresh")


def _bool_env(name: str) -> bool | None:
    v = os.environ.get(name)
    if v is None or v == "":
        return None
    return v not in ("0", "false", "False", "no", "off")


def is_https_request(request: Request, response: Response | None = None) -> bool:
    """True when the browser reached us over TLS (directly or via a proxy)."""
    override = _bool_env("GREVIKT_COOKIE_SECURE")
    if override is not None:
        return override
    if request.url.scheme == "https":
        return True
    # Cloudflare / any reverse proxy: trust the forwarded scheme only from a
    # loopback proxy, the same trust boundary start.py sets for forwarded_allow_ips.
    client = request.client.host if request.client else ""
    if client in ("127.0.0.1", "::1"):
        if request.headers.get("x-forwarded-proto", "").split(",")[0].strip() == "https":
            return True
    return False


def _cookie_kwargs(request: Request, max_age: int, response: Response | None = None) -> dict:
    return {
        "max_age": max_age,
        "path": "/",
        "httponly": True,
        "secure": is_https_request(request, response),
        "samesite": "strict",
    }


def set_session_cookies(request: Request, response: Response, access_token: str,
                        refresh_token: str | None, access_max_age: int,
                        refresh_max_age: int) -> Response:
    """Attach the session cookies to an outgoing response."""
    response.set_cookie(ACCESS_COOKIE, access_token,
                        **_cookie_kwargs(request, access_max_age, response))
    if refresh_token:
        response.set_cookie(REFRESH_COOKIE, refresh_token,
                            **_cookie_kwargs(request, refresh_max_age, response))
    return response


def refresh_access_cookie(request: Request, response: Response,
                          token_payload: dict | None, access_max_age: int,
                          user: dict | None = None) -> None:
    """Slide the access cookie forward when more than half its lifetime has elapsed.

    Without this the access cookie dies after 15 minutes (the default) even
    while the operator is actively using the panel, because the JS cannot read
    the HttpOnly cookie. Re-issuing only past the halfway mark avoids attaching
    a Set-Cookie header to every single response, and minting a fresh JWT
    actually extends the token's ``exp`` claim.
    """
    if request.url.path in _NO_REFRESH_ON:
        return
    # A response header was already set by the handler (login, impersonation...).
    if response.headers.get("set-cookie"):
        return
    if not token_payload or not user:
        return
    import time as _time
    iat = int(token_payload.get("iat") or 0)
    if iat and (_time.time() - iat) < (access_max_age / 2):
        return
    from .auth import create_access_token
    tv = user.get("token_version", 1) or 1
    fresh_token = create_access_token(
        user["id"],
        user["role"],
        impersonated_by=token_payload.get("impersonated_by"),
        token_version=tv,
        expire=access_max_age,
    )
    response.set_cookie(ACCESS_COOKIE, fresh_token,
                        **_cookie_kwargs(request, access_max_age, response))


def clear_session_cookies(request: Request, response: Response) -> Response:
    for name in (ACCESS_COOKIE, REFRESH_COOKIE):
        response.delete_cookie(
            name,
            path="/",
            httponly=True,
            secure=is_https_request(request, response),
            samesite="strict",
        )
    return response


def read_access_cookie(request: Request) -> str | None:
    return request.cookies.get(ACCESS_COOKIE)


def read_refresh_cookie(request: Request) -> str | None:
    return request.cookies.get(REFRESH_COOKIE)

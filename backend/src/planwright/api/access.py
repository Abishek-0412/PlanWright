"""Password for a hosted copy. The home page stays public; everything under /api needs it."""

import base64
import binascii
import secrets

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


class PasswordMiddleware:
    """HTTP Basic, so the browser asks and remembers. Any user name is accepted."""

    def __init__(self, app: ASGIApp, password: str):
        self._app = app
        self._password = password.encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api"):
            return await self._app(scope, receive, send)
        headers = Headers(scope=scope)
        # Browsers add a remembered password to requests from other sites too.
        if headers.get("sec-fetch-site") in ("cross-site", "same-site"):
            return await JSONResponse({"detail": "Open Planwright directly."}, 403)(scope, receive, send)
        if not secrets.compare_digest(_sent_password(headers.get("authorization", "")), self._password):
            response = JSONResponse(
                {"detail": "Enter the password to use Planwright."},
                401,
                {"WWW-Authenticate": 'Basic realm="Planwright", charset="UTF-8"'},
            )
            return await response(scope, receive, send)
        await self._app(scope, receive, send)


def _sent_password(authorization: str) -> bytes:
    scheme, _, encoded = authorization.partition(" ")
    if scheme.lower() != "basic":
        return b""
    try:
        return base64.b64decode(encoded, validate=True).partition(b":")[2]
    except (binascii.Error, ValueError):
        return b""

"""Password for a hosted copy. The home page stays public; everything under /api needs a session."""

import hashlib
import hmac
import secrets
import time
from typing import Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from starlette.datastructures import Headers
from starlette.requests import cookie_parser
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from planwright.api.dependencies import AppContext, get_context
from planwright.core.errors import WrongPasswordError

SESSION_PATH = "/api/session"
# The prefix makes browsers insist on HTTPS and on this exact host.
COOKIE = "__Host-planwright"
SESSION_SECONDS = 30 * 24 * 60 * 60
_MAX_SIGN_IN_BYTES = 4_096


class SignIn(BaseModel):
    password: str = Field(max_length=200)


class Session(BaseModel):
    # "open" is a copy without a password, such as the one on your own computer.
    access: Literal["open", "signed_in", "signed_out"]


def _signature(password: str, expires: str) -> str:
    return hmac.new(password.encode(), f"session:{expires}".encode(), hashlib.sha256).hexdigest()


def _new_token(password: str) -> str:
    expires = str(int(time.time()) + SESSION_SECONDS)
    return f"{expires}.{_signature(password, expires)}"


def _is_valid(token: str, password: str) -> bool:
    """Signed with the password, so changing the password signs everyone out."""
    expires, _, signature = token.partition(".")
    if not secrets.compare_digest(signature.encode(), _signature(password, expires).encode()):
        return False
    return int(expires) > time.time()


router = APIRouter(prefix=SESSION_PATH)


@router.get("")
def read_session(request: Request, context: AppContext = Depends(get_context)) -> Session:
    password = context.settings.password.get_secret_value()
    if not password:
        return Session(access="open")
    is_signed_in = _is_valid(request.cookies.get(COOKIE, ""), password)
    return Session(access="signed_in" if is_signed_in else "signed_out")


@router.post("")
def sign_in(body: SignIn, response: Response, context: AppContext = Depends(get_context)) -> Session:
    password = context.settings.password.get_secret_value()
    if not password:
        return Session(access="open")
    if not secrets.compare_digest(body.password.strip().encode(), password.encode()):
        raise WrongPasswordError()
    response.set_cookie(
        COOKIE, _new_token(password), max_age=SESSION_SECONDS, secure=True, httponly=True, samesite="strict"
    )
    return Session(access="signed_in")


@router.delete("", status_code=204)
def sign_out(response: Response) -> None:
    response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")


class PasswordMiddleware:
    def __init__(self, app: ASGIApp, password: str):
        self._app = app
        self._password = password

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api"):
            return await self._app(scope, receive, send)
        headers = Headers(scope=scope)
        if headers.get("sec-fetch-site") in ("cross-site", "same-site"):
            return await JSONResponse({"detail": "Open Planwright directly."}, 403)(scope, receive, send)
        token = cookie_parser(headers.get("cookie", "")).get(COOKIE, "")
        if scope["path"] != SESSION_PATH and not _is_valid(token, self._password):
            return await JSONResponse({"detail": "Sign in to continue."}, 401)(scope, receive, send)
        if scope["path"] == SESSION_PATH:
            body = await _read_small_body(receive)
            if body is None:
                return await JSONResponse({"detail": "This request is too large."}, 413)(scope, receive, send)
            receive = _replay(body, receive)
        await self._app(scope, receive, send)


async def _read_small_body(receive: Receive) -> bytes | None:
    """Anyone can call the sign-in address, so it must not hold a huge request in memory."""
    body = b""
    while True:
        message = await receive()
        body += message.get("body", b"")
        if len(body) > _MAX_SIGN_IN_BYTES:
            return None
        if not message.get("more_body", False):
            return body


def _replay(body: bytes, receive: Receive) -> Receive:
    messages = [{"type": "http.request", "body": body, "more_body": False}]

    async def replay() -> Message:
        return messages.pop() if messages else await receive()

    return replay

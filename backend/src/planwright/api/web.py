"""The built web app, compressed and cached so that it opens quickly over a slow connection."""

from pathlib import Path

from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Scope


class _WebFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        # The build puts a hash of the content in these names, so a file never changes.
        is_permanent = Path(path).parts[:1] == ("assets",) and response.status_code < 400
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if is_permanent else "no-cache"
        )
        return response


def web_app(directory: Path) -> ASGIApp:
    # Only these files: compressing a plan's live progress would hold it back.
    return GZipMiddleware(_WebFiles(directory=directory, html=True), compresslevel=6)

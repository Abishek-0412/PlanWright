import logging

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from qdrant_client import AsyncQdrantClient

from planwright.api.access import PasswordMiddleware
from planwright.api.access import router as session_router
from planwright.api.dependencies import AppContext
from planwright.api.routes import router
from planwright.api.web import web_app
from planwright.core.config import Settings, get_settings
from planwright.core.errors import ModelNotConfiguredError, PlanwrightError
from planwright.db.migrations import migrate
from planwright.llm.ports import LanguageModel, TextEmbedder
from planwright.llm.providers import build_judge, build_models
from planwright.retrieval.reranker import Reranker
from planwright.retrieval.vectors import QdrantVectors


def create_app(
    settings: Settings | None = None,
    model: LanguageModel | None = None,
    embedder: TextEmbedder | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    migrate(settings.db_path)
    judge = reranker = None
    if model is None:
        try:
            model, embedder = build_models(settings)
            judge = build_judge(settings)
            reranker = Reranker(settings.local_models_dir)
        except ModelNotConfiguredError:
            logging.getLogger(__name__).warning("No model key set: documents work, planning does not")

    app = FastAPI(title="Planwright")
    app.state.context = AppContext(settings, model, embedder, judge, _qdrant(settings), reranker)
    if password := settings.password.get_secret_value():
        app.add_middleware(PasswordMiddleware, password=password)
    # Refuse requests addressed to any other host name (DNS rebinding).
    hosts = ["localhost", "127.0.0.1", settings.public_host]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[host for host in hosts if host])
    app.include_router(session_router)
    app.include_router(router)

    @app.exception_handler(PlanwrightError)
    async def show_expected_error(_: Request, error: PlanwrightError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=error.status_code)

    if settings.frontend_dist.is_dir():
        app.mount("/", web_app(settings.frontend_dist))
    return app


def _qdrant(settings: Settings) -> QdrantVectors | None:
    if not settings.qdrant_url:
        return None
    key = settings.qdrant_api_key.get_secret_value() or None
    # The version check would call the database now, and it may still be starting.
    return QdrantVectors(AsyncQdrantClient(settings.qdrant_url, api_key=key, check_compatibility=False))


def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    settings = get_settings()
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port)

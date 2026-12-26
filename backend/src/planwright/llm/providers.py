"""The only module that names model providers. To add one, add a builder and its defaults in config."""

from langchain_core.language_models import BaseChatModel
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_openai import OpenAIEmbeddings
from langchain_openrouter import ChatOpenRouter

from planwright.core.config import LOCAL_EMBEDDING_MODEL, Settings
from planwright.core.errors import ModelNotConfiguredError
from planwright.llm.chat_model import LangChainEmbedder, LangChainModel
from planwright.llm.decisions import DecisionJudge
from planwright.llm.local_embedder import LocalEmbedder
from planwright.llm.ports import TextEmbedder

_OPENROUTER_MESSAGES = {
    401: "OpenRouter rejected the API key. Check OPENROUTER_API_KEY in backend/.env.",
    402: "The OpenRouter account is out of credit.",
    404: "OpenRouter does not offer this model. Check the model names in backend/.env.",
    429: "OpenRouter's limit was reached. Run it again in a minute. If it keeps failing, today's free "
    "requests may be used up.",
}


def build_models(settings: Settings) -> tuple[LangChainModel, TextEmbedder]:
    if settings.model_provider == "ollama":
        return _ollama(settings)
    return _openrouter(settings)


def build_judge(settings: Settings) -> DecisionJudge | None:
    models = _split(settings.decision_models)
    if settings.model_provider != "openrouter" or not models:
        return None
    return DecisionJudge(settings, models)


def _split(models: str) -> list[str]:
    """Read "first,second", where the next model is used when one is busy or unavailable."""
    return [name.strip() for name in models.split(",") if name.strip()]


def _reasoning(effort: str) -> dict | None:
    if effort == "off":
        return {"enabled": False}
    return {"effort": effort} if effort else None


def _ollama(settings: Settings) -> tuple[LangChainModel, TextEmbedder]:
    def create(model: str) -> BaseChatModel:
        return ChatOllama(
            model=model,
            base_url=settings.ollama_url,
            num_ctx=settings.limits.context_tokens,
            num_predict=settings.limits.max_output_tokens,
            temperature=0.1,
            # Without this, small models can repeat one list item until they reach the output limit.
            repeat_penalty=1.15,
            repeat_last_n=256,
            client_kwargs={"timeout": settings.model_timeout_seconds},
        )

    def explain(error: Exception) -> str:
        if getattr(error, "status_code", None) == 404:
            return f"Ollama does not have this model yet. Run: ollama pull {settings.planner_model}"
        if isinstance(error, ConnectionError) or "Connect" in type(error).__name__:
            return "Ollama is not running. Start it with ./start.sh and run this again."
        return "The local model did not finish. Run it again, or use a smaller change."

    embeddings = OllamaEmbeddings(model=settings.embedding_model, base_url=settings.ollama_url)
    return (
        _language_model(settings, create, explain),
        LangChainEmbedder(settings.embedding_model, embeddings, explain),
    )


def _openrouter(settings: Settings) -> tuple[LangChainModel, TextEmbedder]:
    if not settings.openrouter_api_key.get_secret_value().strip():
        raise ModelNotConfiguredError()

    def create(model: str) -> BaseChatModel:
        return ChatOpenRouter(
            model=model,
            reasoning=_reasoning(settings.reasoning_effort),
            api_key=settings.openrouter_api_key,
            base_url=settings.openrouter_base_url,
            timeout=settings.model_timeout_seconds * 1000,
            max_tokens=settings.limits.max_output_tokens,
            # LangChainModel moves on to the next model instead of repeating a failed one.
            max_retries=0,
        )

    def explain(error: Exception) -> str:
        status = getattr(error, "status_code", None)
        return _OPENROUTER_MESSAGES.get(status, "The model did not respond properly. Run it again.")

    model = _language_model(settings, create, explain)
    if settings.embedding_model == LOCAL_EMBEDDING_MODEL:
        return model, LocalEmbedder(LOCAL_EMBEDDING_MODEL, settings.local_models_dir)
    embeddings = OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.openrouter_api_key,
        base_url=settings.openrouter_base_url,
        # Send plain text: token ids are an OpenAI-only input format.
        check_embedding_ctx_length=False,
        chunk_size=64,
        # Search falls back to keywords, so a slow embedding service is not worth waiting for.
        timeout=15,
        max_retries=0,
    )
    return model, LangChainEmbedder(settings.embedding_model, embeddings, explain)


def _language_model(settings: Settings, create, explain) -> LangChainModel:
    models = {
        "reader": [create(name) for name in _split(settings.reader_model)],
        "planner": [create(name) for name in _split(settings.planner_model)],
    }
    return LangChainModel(models, settings.limits.parallel_calls, settings.model_timeout_seconds, explain)

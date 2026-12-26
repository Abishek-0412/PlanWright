class PlanwrightError(Exception):
    """An expected failure. The message is safe to show to the user."""

    status_code = 400


class NotFoundError(PlanwrightError):
    status_code = 404


class WrongPasswordError(PlanwrightError):
    status_code = 401

    def __init__(self) -> None:
        super().__init__("That password isn’t right. Check it and try again.")


class ConflictError(PlanwrightError):
    status_code = 409


class UnreadableFileError(PlanwrightError):
    status_code = 422


class ModelError(PlanwrightError):
    status_code = 502


class VectorStoreError(PlanwrightError):
    status_code = 502

    def __init__(self) -> None:
        super().__init__("The vector database is not responding. Try again in a minute.")


class ModelNotConfiguredError(ModelError):
    status_code = 503

    def __init__(self) -> None:
        super().__init__(
            "No OpenRouter key is set. Add OPENROUTER_API_KEY to backend/.env and restart the server."
        )

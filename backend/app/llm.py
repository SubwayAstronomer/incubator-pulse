"""Model selection. Production uses Gemini through Pydantic AI; tests pass a FunctionModel."""

import os

from pydantic_ai.models import Model

from app.config import get_settings

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

_override: Model | str | None = None


def set_model_override(model: Model | str | None) -> None:
    """Used by tests and the offline demo to swap in a scripted model."""
    global _override
    _override = model


def get_model() -> Model | str:
    if _override is not None:
        return _override
    return get_settings().llm_model

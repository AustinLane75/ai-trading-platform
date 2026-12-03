"""The AI model behind our own small interface.

`AIClient.structured()` asks the model for an answer shaped like a Pydantic
model (OpenAI Structured Outputs), so we always get fields we can validate,
never free text we have to guess at. Tests use `FakeAI` (fake.py).
"""

from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol, TypeVar

from openai import OpenAI
from pydantic import BaseModel

from app.core.config import get_settings

T = TypeVar("T", bound=BaseModel)


class AINotConfiguredError(Exception):
    """No OPENAI_API_KEY in the environment."""


class AIError(Exception):
    """The model was unreachable, refused, or returned nothing usable."""


@dataclass(frozen=True)
class Usage:
    model: str
    input_tokens: int
    output_tokens: int


class AIClient(Protocol):
    model: str

    def structured(
        self, instructions: str, prompt: str, schema: type[T], max_output_tokens: int
    ) -> tuple[T, Usage]: ...


class OpenAIClient:
    def __init__(self, api_key: str, model: str) -> None:
        # Short timeout and two retries: a stuck request should fail, not hang a page.
        self._client = OpenAI(api_key=api_key, timeout=60, max_retries=2)
        self.model = model

    def structured(
        self, instructions: str, prompt: str, schema: type[T], max_output_tokens: int
    ) -> tuple[T, Usage]:
        try:
            response = self._client.responses.parse(
                model=self.model,
                instructions=instructions,
                input=prompt,
                text_format=schema,
                max_output_tokens=max_output_tokens,
                store=False,  # don't keep our prompts on OpenAI's side
            )
        except Exception as exc:  # network, auth, rate limit, spend limit
            raise AIError(f"OpenAI request failed: {exc}") from exc
        parsed = response.output_parsed
        usage = response.usage
        if parsed is None:
            raise AIError("The model did not return a usable answer (it may have refused).")
        return parsed, Usage(
            model=self.model,
            input_tokens=usage.input_tokens if usage else 0,
            output_tokens=usage.output_tokens if usage else 0,
        )


@lru_cache
def _openai_client(api_key: str, model: str) -> OpenAIClient:
    return OpenAIClient(api_key, model)


def get_ai_client() -> AIClient:
    """FastAPI dependency. Tests replace it with FakeAI."""
    settings = get_settings()
    if not settings.openai_configured:
        raise AINotConfiguredError
    assert settings.openai_api_key  # noqa: S101 - narrowed above
    return _openai_client(settings.openai_api_key.get_secret_value(), settings.openai_model)

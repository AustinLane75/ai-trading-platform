"""A scripted stand-in for the model, for tests. Never calls the network."""

from collections.abc import Callable

from pydantic import BaseModel

from app.modules.ai.client import AIError, T, Usage


class FakeAI:
    model = "fake-model"

    def __init__(self) -> None:
        # schema class -> function(prompt) -> instance of that schema
        self.answers: dict[type[BaseModel], Callable[[str], BaseModel]] = {}
        self.prompts: list[tuple[str, str]] = []
        self.fail = False

    def structured(
        self, instructions: str, prompt: str, schema: type[T], max_output_tokens: int
    ) -> tuple[T, Usage]:
        self.prompts.append((instructions, prompt))
        if self.fail or schema not in self.answers:
            raise AIError("simulated failure")
        answer = self.answers[schema](prompt)
        assert isinstance(answer, schema)  # noqa: S101
        return answer, Usage(model=self.model, input_tokens=1200, output_tokens=300)

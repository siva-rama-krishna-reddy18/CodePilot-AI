import json
from typing import Any, TypeVar

import anthropic
from pydantic import BaseModel

from app.core.config import settings

T = TypeVar("T", bound=BaseModel)


class AnthropicProvider:
    def __init__(self, model: str | None = None):
        self.client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
        self.model = model or settings.llm_model

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        output_schema: type[T],
        temperature: float = 0.0,
    ) -> T:
        schema = output_schema.model_json_schema()

        tool_name = f"extract_{output_schema.__name__.lower()}"
        tool = {
            "name": tool_name,
            "description": f"Extract structured data as {output_schema.__name__}",
            "input_schema": schema,
        }

        response = await self.client.messages.create(
            model=self.model,
            max_tokens=16000,
            system=system_prompt,
            tools=[tool],
            tool_choice={"type": "tool", "name": tool_name},
            messages=[
                {"role": "user", "content": user_prompt},
            ],
        )

        for block in response.content:
            if block.type == "tool_use":
                return output_schema.model_validate(block.input)

        raise ValueError("No structured output returned from model")

    async def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
    ) -> str:
        response = await self.client.messages.create(
            model=self.model,
            max_tokens=16000,
            system=system_prompt,
            messages=[
                {"role": "user", "content": user_prompt},
            ],
        )
        return next(
            (b.text for b in response.content if b.type == "text"), ""
        )

    async def generate_with_tools(
        self,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        response = await self.client.messages.create(
            model=self.model,
            max_tokens=16000,
            system=system_prompt,
            messages=messages,
            tools=tools,
        )

        result: dict[str, Any] = {
            "content": next(
                (b.text for b in response.content if b.type == "text"), None
            ),
            "tool_calls": [],
            "usage": {
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
            },
        }

        for block in response.content:
            if block.type == "tool_use":
                result["tool_calls"].append({
                    "id": block.id,
                    "name": block.name,
                    "arguments": block.input,
                })

        return result


def get_llm_provider() -> AnthropicProvider:
    return AnthropicProvider()

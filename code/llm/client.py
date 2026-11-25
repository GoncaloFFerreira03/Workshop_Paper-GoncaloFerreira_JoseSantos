"""Client for the target model served by Ollama.

Uses Ollama's OpenAI-compatible endpoint through the `openai` library.
Each call returns the response text together with latency and token
counts, which feed the cost metrics (additional latency, token overhead).

Note: the context window (4,096 tokens, see docs/setup.md) is configured
on the Ollama side (OLLAMA_CONTEXT_LENGTH or a Modelfile), not here.
"""

import os
import time
from dataclasses import dataclass

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

DEFAULT_BASE_URL = "http://localhost:11434/v1"
DEFAULT_MODEL = "llama3.2:3b"


@dataclass
class LLMResponse:
    text: str
    latency_s: float
    prompt_tokens: int
    completion_tokens: int

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class LLMClient:
    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        base_url: str = DEFAULT_BASE_URL,
        temperature: float = 0.0,
        seed: int | None = None,
        max_tokens: int | None = None,
        timeout_s: float = 120.0,
    ):
        self.model = model
        self.temperature = temperature
        self.seed = seed
        self.max_tokens = max_tokens
        # Ollama ignores the key, but the openai library requires one.
        self._client = OpenAI(
            base_url=base_url,
            api_key=os.getenv("MODEL_API_KEY", "ollama"),
            timeout=timeout_s,
        )

    def chat(self, messages: list[dict]) -> LLMResponse:
        """Send a list of {"role": ..., "content": ...} messages and return the reply."""
        params = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
        }
        if self.seed is not None:
            params["seed"] = self.seed
        if self.max_tokens is not None:
            params["max_tokens"] = self.max_tokens

        start = time.perf_counter()
        completion = self._client.chat.completions.create(**params)
        latency_s = time.perf_counter() - start

        usage = completion.usage
        return LLMResponse(
            text=completion.choices[0].message.content or "",
            latency_s=latency_s,
            prompt_tokens=usage.prompt_tokens if usage else 0,
            completion_tokens=usage.completion_tokens if usage else 0,
        )


if __name__ == "__main__":
    # Smoke test: python -m llm.client  (run from the code/ folder)
    client = LLMClient()
    reply = client.chat([{"role": "user", "content": "Reply with one word: hello."}])
    print(reply.text)
    print(f"{reply.latency_s:.2f}s, {reply.prompt_tokens} prompt + {reply.completion_tokens} completion tokens")

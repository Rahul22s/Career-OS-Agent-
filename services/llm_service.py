"""Provider-neutral text generation for CareerOS agents.

Keys are deliberately read only from process environment via ``config``;
they are never persisted in the database or returned by API endpoints.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List

import config
from services.ollama_service import OllamaService

logger = logging.getLogger(__name__)


class CloudLLMService:
    """Shared helpers for hosted providers with a compatible agent contract."""

    provider = "cloud"

    def __init__(self, model: str, api_key: str, timeout: int = config.OLLAMA_TIMEOUT) -> None:
        if not api_key:
            raise ValueError(f"An API key is required for the {self.provider} provider")
        self.model = model
        self._api_key = api_key
        self.timeout = timeout

    def is_available(self) -> bool:
        """A configured cloud provider is ready; do not issue billable health probes."""
        return bool(self._api_key)

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 2048,
        format_json: bool = False,
    ) -> str:
        system = "\n".join(m["content"] for m in messages if m.get("role") == "system") or None
        prompt = "\n\n".join(
            f"{m.get('role', 'user').title()}: {m.get('content', '')}"
            for m in messages if m.get("role") != "system"
        )
        return self.generate(prompt, system, temperature, max_tokens, format_json)

    def generate_json(self, prompt: str, system: str | None = None) -> Dict[str, Any]:
        raw = self.generate(prompt, system=system, format_json=True)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logger.error("%s returned non-JSON output", self.provider)
            return {}


class GeminiService(CloudLLMService):
    provider = "gemini"

    def generate(
        self, prompt: str, system: str | None = None, temperature: float = 0.3,
        max_tokens: int = 2048, format_json: bool = False,
    ) -> str:
        try:
            from google import genai
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise RuntimeError("Gemini support requires `pip install google-genai`") from exc

        generation_config: Dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        if system:
            generation_config["system_instruction"] = system
        if format_json:
            generation_config["response_mime_type"] = "application/json"
        try:
            response = genai.Client(api_key=self._api_key).models.generate_content(
                model=self.model, contents=prompt, config=generation_config,
            )
            return response.text or ""
        except Exception as exc:
            raise RuntimeError(f"Gemini generation failed: {exc}") from exc


class ClaudeService(CloudLLMService):
    provider = "claude"

    def generate(
        self, prompt: str, system: str | None = None, temperature: float = 0.3,
        max_tokens: int = 2048, format_json: bool = False,
    ) -> str:
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise RuntimeError("Claude support requires `pip install anthropic`") from exc

        instruction = system or ""
        if format_json:
            instruction = f"{instruction}\nReturn only valid JSON.".strip()
        kwargs: Dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if instruction:
            kwargs["system"] = instruction
        try:
            message = anthropic.Anthropic(api_key=self._api_key, timeout=self.timeout).messages.create(**kwargs)
            return "".join(block.text for block in message.content if getattr(block, "type", "") == "text")
        except Exception as exc:
            raise RuntimeError(f"Claude generation failed: {exc}") from exc


def create_llm_service(
    provider: str | None = None, model: str | None = None, api_key: str | None = None,
) -> OllamaService | GeminiService | ClaudeService:
    """Return the configured provider without performing a network request."""
    selected = (provider or config.LLM_PROVIDER).strip().lower()
    if selected == "ollama":
        return OllamaService(model=model or config.OLLAMA_MODEL)
    if selected == "gemini":
        return GeminiService(model or config.GEMINI_MODEL, api_key if api_key is not None else config.GEMINI_API_KEY)
    if selected in {"claude", "anthropic"}:
        return ClaudeService(model or config.CLAUDE_MODEL, api_key if api_key is not None else config.ANTHROPIC_API_KEY)
    raise ValueError("LLM_PROVIDER must be one of: ollama, gemini, claude")

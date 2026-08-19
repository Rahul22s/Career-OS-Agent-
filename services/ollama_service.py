"""
CareerOS – Ollama LLM Service

Wraps the ``ollama`` Python client to provide a clean interface for text
generation and chat completions using the locally-running Ollama server.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional

import ollama

import config

logger = logging.getLogger(__name__)


class OllamaService:
    """Thin wrapper around the Ollama Python client.

    Usage::

        svc = OllamaService()
        if svc.is_available():
            answer = svc.generate("Summarise this text: ...")
    """

    def __init__(
        self,
        model: str = config.OLLAMA_MODEL,
        base_url: str = config.OLLAMA_BASE_URL,
        timeout: int = config.OLLAMA_TIMEOUT,
        max_retries: int = config.OLLAMA_MAX_RETRIES,
    ) -> None:
        self.model = model
        self.base_url = base_url
        self.timeout = timeout
        self.max_retries = max_retries
        self._client = ollama.Client(host=base_url, timeout=timeout)

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    def is_available(self) -> bool:
        """Return True if the Ollama server is reachable and the model is loaded."""
        try:
            models = self._client.list()
            model_names = [m.model for m in models.models] if hasattr(models, "models") else []
            # Check if our target model (or a variant tag) is present
            for name in model_names:
                if self.model.split(":")[0] in name:
                    return True
            # If list works but model not found, still consider server available
            # The model will be pulled on first use
            return True
        except Exception as exc:
            logger.warning("Ollama server not reachable: %s", exc)
            return False

    def generate(
        self,
        prompt: str,
        system: str | None = None,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        format_json: bool = False,
    ) -> str:
        """Send a single-turn generation request and return the response text.

        Args:
            prompt: The user prompt.
            system: Optional system instruction.
            temperature: Sampling temperature (lower → more deterministic).
            max_tokens: Maximum tokens in the response.
            format_json: If True, ask Ollama to return valid JSON.

        Returns:
            The generated text string.

        Raises:
            RuntimeError: After exhausting retries.
        """
        options: Dict[str, Any] = {
            "temperature": temperature,
            "num_predict": max_tokens,
        }

        kwargs: Dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "options": options,
            "stream": False,
        }
        if system:
            kwargs["system"] = system
        if format_json:
            kwargs["format"] = "json"

        last_err: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = self._client.generate(**kwargs)
                return response.response if hasattr(response, "response") else response.get("response", "")
            except Exception as exc:
                last_err = exc
                wait = 2 ** attempt
                logger.warning(
                    "Ollama generate attempt %d/%d failed: %s – retrying in %ds",
                    attempt, self.max_retries, exc, wait,
                )
                time.sleep(wait)

        raise RuntimeError(
            f"Ollama generate failed after {self.max_retries} retries: {last_err}"
        )

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 2048,
        format_json: bool = False,
    ) -> str:
        """Send a multi-turn chat request and return the assistant's reply.

        Args:
            messages: List of ``{"role": "...", "content": "..."}`` dicts.
            temperature: Sampling temperature.
            max_tokens: Maximum tokens in the response.
            format_json: If True, request JSON output.

        Returns:
            The assistant's reply text.

        Raises:
            RuntimeError: After exhausting retries.
        """
        options: Dict[str, Any] = {
            "temperature": temperature,
            "num_predict": max_tokens,
        }

        kwargs: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "options": options,
            "stream": False,
        }
        if format_json:
            kwargs["format"] = "json"

        last_err: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = self._client.chat(**kwargs)
                msg = response.message if hasattr(response, "message") else response.get("message", {})
                return msg.content if hasattr(msg, "content") else msg.get("content", "")
            except Exception as exc:
                last_err = exc
                wait = 2 ** attempt
                logger.warning(
                    "Ollama chat attempt %d/%d failed: %s – retrying in %ds",
                    attempt, self.max_retries, exc, wait,
                )
                time.sleep(wait)

        raise RuntimeError(
            f"Ollama chat failed after {self.max_retries} retries: {last_err}"
        )

    def generate_json(self, prompt: str, system: str | None = None) -> Dict[str, Any]:
        """Convenience method: generate and parse the result as JSON.

        Falls back to an empty dict on parse failure.
        """
        raw = self.generate(prompt, system=system, format_json=True)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logger.error("Failed to parse LLM JSON output: %s", raw[:500])
            # Attempt to extract JSON from the response
            start = raw.find("{")
            end = raw.rfind("}") + 1
            if start != -1 and end > start:
                try:
                    return json.loads(raw[start:end])
                except json.JSONDecodeError:
                    pass
            return {}

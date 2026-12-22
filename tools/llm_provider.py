"""Provider abstraction, quota guard, and deterministic fallback chain."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any, Callable, Protocol


@dataclass
class ProviderResponse:
    text: str
    provider_name: str
    model_name: str | None
    mode: str
    fallback_used: bool = False
    error: str | None = None


class LLMProvider(Protocol):
    name: str

    def generate(self, prompt: str, system_prompt: str, structured_json: bool = False) -> ProviderResponse:
        ...


class GeminiQuotaGuard:
    """Protects free-tier Gemini API usage with call caps and backoff retries."""

    def __init__(
        self,
        max_live_calls: int = 10,
        min_interval_seconds: float = 0.0,
        max_retries: int = 2,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_live_calls = max_live_calls
        self.min_interval_seconds = min_interval_seconds
        self.max_retries = max_retries
        self.sleep_fn = sleep_fn
        self.live_calls = 0
        self._last_call_ts = 0.0

    def execute(self, fn: Callable[[], str]) -> str:
        if self.live_calls >= self.max_live_calls:
            raise RuntimeError(f"GeminiQuotaGuard: max_live_calls ({self.max_live_calls}) reached")
        if self.min_interval_seconds > 0 and self._last_call_ts > 0:
            elapsed = time.monotonic() - self._last_call_ts
            if elapsed < self.min_interval_seconds:
                self.sleep_fn(self.min_interval_seconds - elapsed)

        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                self.live_calls += 1
                self._last_call_ts = time.monotonic()
                return fn()
            except Exception as exc:
                last_exc = exc
                msg = str(exc).lower()
                is_transient = ("429" in msg) or ("rate" in msg) or ("resource_exhausted" in msg) or ("503" in msg)
                if not is_transient or attempt >= self.max_retries:
                    raise
                self.sleep_fn(float(2 ** attempt))
        raise RuntimeError(str(last_exc))


class OfflineDeterministicProvider:
    """Zero-API deterministic fallback synthesizing summary from grounded sources."""

    name = "offline_deterministic"

    def __init__(self, fallback_builder: Callable[[], str]) -> None:
        self.fallback_builder = fallback_builder

    def generate(self, prompt: str, system_prompt: str, structured_json: bool = False) -> ProviderResponse:
        return ProviderResponse(
            text=self.fallback_builder(),
            provider_name=self.name,
            model_name=None,
            mode="OFFLINE_DETERMINISTIC_ONLY",
            fallback_used=False,
        )


class GeminiAPIProvider:
    """Lazy google-genai provider guarded by GeminiQuotaGuard."""

    name = "gemini_api"

    def __init__(
        self,
        model_name: str = "gemini-3.5-flash-lite",
        api_key: str | None = None,
        quota_guard: GeminiQuotaGuard | None = None,
        caller: Callable[[str, str, str, str], str] | None = None,
    ) -> None:
        self.model_name = model_name
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        self.quota_guard = quota_guard or GeminiQuotaGuard()
        self.caller = caller

    def _call_sdk(self, prompt: str, system_prompt: str, structured_json: bool) -> str:
        from google import genai
        from google.genai import types

        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is not configured")
        client = genai.Client(api_key=self.api_key)
        cfg_kwargs: dict[str, Any] = {
            "system_instruction": system_prompt,
            "temperature": 0.1,
        }
        if structured_json:
            cfg_kwargs["response_mime_type"] = "application/json"
        response = client.models.generate_content(
            model=self.model_name,
            contents=prompt,
            config=types.GenerateContentConfig(**cfg_kwargs),
        )
        return (response.text or "").strip()

    def generate(self, prompt: str, system_prompt: str, structured_json: bool = False) -> ProviderResponse:
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY unavailable")
        if self.caller is not None:
            text = self.quota_guard.execute(
                lambda: self.caller(prompt, system_prompt, self.model_name, self.api_key or "")
            )
        else:
            text = self.quota_guard.execute(
                lambda: self._call_sdk(prompt, system_prompt, structured_json)
            )
        return ProviderResponse(
            text=text,
            provider_name=self.name,
            model_name=self.model_name,
            mode="GEMINI_API_LIVE",
            fallback_used=False,
        )


class FallbackProviderChain:
    """Attempts primary provider and falls back cleanly to deterministic provider on failure."""

    def __init__(self, primary: LLMProvider, fallback: LLMProvider) -> None:
        self.primary = primary
        self.fallback = fallback

    def generate(self, prompt: str, system_prompt: str, structured_json: bool = False) -> ProviderResponse:
        try:
            return self.primary.generate(prompt, system_prompt, structured_json=structured_json)
        except Exception as exc:
            fb = self.fallback.generate(prompt, system_prompt, structured_json=structured_json)
            return ProviderResponse(
                text=fb.text,
                provider_name=fb.provider_name,
                model_name=fb.model_name,
                mode="GEMINI_QUOTA_OR_API_FALLBACK",
                fallback_used=True,
                error=str(exc),
            )

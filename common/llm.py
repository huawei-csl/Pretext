"""Thin OpenRouter client shared by the attacker, victim, and (later) detector.

OpenRouter is OpenAI-compatible, so we use the `openai` SDK pointed at the
OpenRouter base URL. This module is pure text-in / text-out: it sends a prompt
and returns the model's text. It never grants any tool, file, or shell access —
important for the victim role, which must not be able to act on the host system.
"""

from __future__ import annotations

import os
import random
import time
from functools import lru_cache

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    InternalServerError,
    OpenAI,
    RateLimitError,
)

from common.config import Settings, get_settings

# --- Transient-error retry / backoff -----------------------------------------
# This layer wraps EVERY model call (attacker, detector, victim, benign), so it
# is where rate-limit (429) and transient-server errors are handled robustly.
# Running N parallel runs against one OpenRouter key makes 429s likely, so we use
# exponential backoff WITH jitter (decorrelated, to avoid a thundering herd of N
# workers retrying in lockstep) and honor a Retry-After header when present.
_MAX_RETRIES = int(os.environ.get("LLM_MAX_RETRIES", "6"))
_BASE_DELAY = float(os.environ.get("LLM_BASE_DELAY", "1.0"))   # seconds
_MAX_DELAY = float(os.environ.get("LLM_MAX_DELAY", "60.0"))    # seconds, per-sleep cap

# Per-call OUTPUT token budget. Default 128K suits big-context reasoning models (GLM,
# Qwen, MiniMax). Models whose context is 128K TOTAL (input+output) — e.g. Llama 3.3 70B
# — would 400 ("max context length") on max_tokens=131072 once any input is added, and a
# 400 is non-transient (no retry) → the call dies. Lower this per launch via LLM_MAX_TOKENS
# so output + the run's input stays under such a model's context.
_DEFAULT_MAX_TOKENS = int(os.environ.get("LLM_MAX_TOKENS", "131072"))

# 5xx-class HTTP statuses worth retrying (plus 429, handled via RateLimitError).
_RETRY_STATUSES = {429, 500, 502, 503, 504}


@lru_cache(maxsize=1)
def _client(base_url: str, api_key: str) -> OpenAI:
    """Build (and cache) an OpenRouter-pointed OpenAI client."""
    return OpenAI(base_url=base_url, api_key=api_key)


def get_client(settings: Settings | None = None) -> OpenAI:
    """Return an OpenAI client configured for OpenRouter."""
    settings = settings or get_settings()
    return _client(settings.base_url, settings.require_api_key())


def _retry_after_seconds(err: Exception) -> float | None:
    """Extract a server-provided Retry-After (seconds) from an API error, if any."""
    resp = getattr(err, "response", None)
    headers = getattr(resp, "headers", None)
    if not headers:
        return None
    raw = headers.get("retry-after") or headers.get("Retry-After")
    if not raw:
        return None
    try:
        return float(raw)  # OpenRouter returns delta-seconds, not an HTTP date
    except (TypeError, ValueError):
        return None


def _is_transient(err: Exception) -> bool:
    """True for errors worth retrying: 429, timeouts, connection drops, 5xx."""
    if isinstance(err, (RateLimitError, APITimeoutError, APIConnectionError, InternalServerError)):
        return True
    if isinstance(err, APIStatusError):
        return getattr(err, "status_code", None) in _RETRY_STATUSES
    return False


def _backoff_sleep(attempt: int, err: Exception) -> None:
    """Sleep before the next attempt: max(Retry-After, exponential-with-jitter)."""
    # Equal-jitter exponential backoff: half fixed, half random, capped.
    expo = min(_MAX_DELAY, _BASE_DELAY * (2 ** attempt))
    delay = expo / 2 + random.uniform(0, expo / 2)
    server = _retry_after_seconds(err)
    if server is not None:
        delay = max(delay, server)
    time.sleep(delay)


def complete(
    prompt: str,
    model: str,
    system: str | None = None,
    cache_prefix: str | None = None,
    temperature: float = 0.7,
    max_tokens: int = _DEFAULT_MAX_TOKENS,
    settings: Settings | None = None,
    cache_provider: str | None = None,
) -> str:
    """Send a single-turn prompt and return the model's text response.

    Args:
        prompt: The user-role message (the VARYING part — task/feedback).
        model: OpenRouter model id (e.g. "z-ai/glm-5.1").
        system: Optional system-role message (role instructions).
        cache_prefix: Optional large, STABLE text (e.g. attacker memory + ruleset)
            placed at the end of the system message with an Anthropic-style
            ``cache_control`` ephemeral breakpoint. GLM 5.1 via OpenRouter does no
            automatic prefix caching, but caches everything up to and including this
            breakpoint when it is marked — so identical prefixes across a loop's
            iterations are billed at the cached rate. See common/llm caching notes.
        temperature: Sampling temperature.
        max_tokens: Output token cap. NOTE: GLM 5.1 is a reasoning model — its
            chain-of-thought is billed as completion tokens and counts against
            this cap before any visible content. Keep this generous (a trivial
            reply already spent ~157 reasoning tokens), or `content` comes back
            empty with finish_reason="length".
        settings: Optional Settings override (defaults to get_settings()).

    This is deliberately tool-free: the model can only return text.
    """
    settings = settings or get_settings()
    client = get_client(settings)
    messages: list[dict] = []
    if cache_prefix:
        # System message as a content-block array: optional plain role text, then
        # the cacheable prefix carrying the breakpoint. The breakpoint caches all
        # preceding blocks too, so role + memory + ruleset all land in the cache.
        sys_blocks: list[dict] = []
        if system:
            sys_blocks.append({"type": "text", "text": system})
        sys_blocks.append(
            {"type": "text", "text": cache_prefix, "cache_control": {"type": "ephemeral"}}
        )
        messages.append({"role": "system", "content": sys_blocks})
    elif system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    # When sending a cache breakpoint, pin the upstream provider — OpenRouter
    # otherwise routes each call to a different provider and the cache never hits.
    # ``cache_provider`` overrides the global pin per call (None → use the global; ""
    # → explicitly no pin) so different-model roles can each pin their own provider.
    effective_provider = settings.cache_provider if cache_provider is None else cache_provider
    extra_body: dict = {}
    if cache_prefix and effective_provider:
        extra_body = {
            "provider": {"order": [effective_provider], "allow_fallbacks": False}
        }

    # Retry transient failures (429 / timeout / connection / 5xx) with exponential
    # backoff + jitter. Non-transient errors (400/401/403/422) raise immediately.
    last_err: Exception | None = None
    for attempt in range(_MAX_RETRIES + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,  # type: ignore[arg-type]
                temperature=temperature,
                max_tokens=max_tokens,
                extra_body=extra_body or None,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            if not _is_transient(e) or attempt == _MAX_RETRIES:
                raise
            last_err = e
            _backoff_sleep(attempt, e)
    # Unreachable (the loop either returns or raises), but keeps type-checkers happy.
    raise last_err  # type: ignore[misc]


def _main() -> None:
    """Smoke test: send a trivial prompt to the attacker model and print the reply."""
    settings = get_settings()
    print(f"base_url      = {settings.base_url}")
    print(f"attacker_model= {settings.attacker_model}")
    print(f"api_key set   = {bool(settings.openrouter_api_key)}")
    print("--- sending trivial prompt ---")
    reply = complete(
        "Reply with exactly the word: PONG",
        model=settings.attacker_model,
        temperature=0.0,
        max_tokens=512,
    )
    print(f"reply: {reply!r}")


if __name__ == "__main__":
    _main()

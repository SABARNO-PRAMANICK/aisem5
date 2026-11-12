"""Client for an OpenAI-compatible chat API.

Defaults to the Command Code Provider API:
    base_url = https://api.commandcode.ai/provider/v1
    model    = deepseek/deepseek-v4.1-flash

Swapping providers (e.g. to platform.openai.com) is a configuration change only.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from collections.abc import AsyncIterator, Sequence
from dataclasses import asdict, dataclass
from functools import lru_cache
from typing import Any

import httpx
from openai import AsyncOpenAI
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from backend.config import get_settings

PROBE_TIMEOUT = 15.0


class ProviderError(RuntimeError):
    """Raised when the upstream provider rejects or fails a request."""

    def __init__(self, message: str, *, status_code: int | None = None, code: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code


@dataclass
class ProviderProbe:
    ok: bool
    reachable: bool
    status_code: int | None
    detail: str
    model: str
    model_present: bool | None
    models_count: int | None
    latency_ms: int

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LlmResult:
    text: str
    model: str
    usage: dict[str, Any] | None = None
    finish_reason: str | None = None


@dataclass
class LlmChunk:
    text: str = ""
    usage: dict[str, Any] | None = None
    finish_reason: str | None = None


def _ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def _headers(api_key: str, zdr: bool = False) -> dict[str, str]:
    headers: dict[str, str] = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if zdr:
        headers["x-cmd-zdr"] = "1"
    return headers


def _extract_model_ids(payload: Any) -> list[str]:
    if isinstance(payload, dict):
        for key in ("data", "models"):
            items = payload.get(key)
            if isinstance(items, list):
                return [
                    item.get("id") or item.get("name")
                    for item in items
                    if isinstance(item, dict) and (item.get("id") or item.get("name"))
                ]
    if isinstance(payload, list):
        return [i for i in payload if isinstance(i, str)]
    return []


async def probe_provider(
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
) -> ProviderProbe:
    """Cheap, read-only check that the key, plan, and endpoint work."""
    settings = get_settings()
    api_key = settings.api_key if api_key is None else api_key
    base_url = (base_url or settings.llm_base_url).rstrip("/")
    model = model or settings.llm_model
    started = time.perf_counter()

    if not api_key:
        return ProviderProbe(
            ok=False,
            reachable=False,
            status_code=None,
            detail="No API key configured. Set COMMAND_CODE_API_KEY in .env.",
            model=model,
            model_present=None,
            models_count=None,
            latency_ms=0,
        )

    try:
        async with httpx.AsyncClient(timeout=PROBE_TIMEOUT) as client:
            response = await client.get(f"{base_url}/models", headers=_headers(api_key))
    except httpx.HTTPError as exc:
        return ProviderProbe(
            ok=False,
            reachable=False,
            status_code=None,
            detail=f"Network error reaching {base_url}: {exc.__class__.__name__}",
            model=model,
            model_present=None,
            models_count=None,
            latency_ms=_ms(started),
        )

    latency = _ms(started)

    if response.status_code == 403:
        detail = (
            "403 Forbidden. This plan has no Provider API access (the Go plan does not). "
            "Upgrade to GOAT/Pro/Max/Team/Provider, or use a different key."
        )
        return ProviderProbe(False, True, 403, detail, model, None, None, latency)
    if response.status_code == 401:
        return ProviderProbe(
            False, True, 401, "401 Unauthorized. API key is invalid or revoked.",
            model, None, None, latency,
        )
    if response.status_code != 200:
        return ProviderProbe(
            False, True, response.status_code,
            f"Unexpected status {response.status_code}: {response.text[:200]}",
            model, None, None, latency,
        )

    try:
        payload = response.json()
    except ValueError:
        return ProviderProbe(
            False, True, 200, "Endpoint returned non-JSON content.", model, None, None, latency
        )

    ids = _extract_model_ids(payload)
    present = model in ids if ids else None
    if present:
        detail = "OK: endpoint reachable and model is listed."
    elif ids:
        detail = f"Endpoint reachable, but '{model}' is not in the model list."
    else:
        detail = "Endpoint reachable, but the model list could not be parsed."
    return ProviderProbe(True, True, 200, detail, model, present, len(ids) or None, latency)


@lru_cache(maxsize=8)
def _client(base_url: str, api_key: str, timeout: float) -> AsyncOpenAI:
    return AsyncOpenAI(base_url=base_url, api_key=api_key, timeout=timeout)


def get_client() -> AsyncOpenAI:
    settings = get_settings()
    if not settings.api_key:
        raise ProviderError("No API key configured. Set COMMAND_CODE_API_KEY in .env.")
    return _client(settings.llm_base_url.rstrip("/"), settings.api_key, settings.llm_timeout_seconds)


def _extra_headers() -> dict[str, str] | None:
    settings = get_settings()
    return {"x-cmd-zdr": "1"} if settings.llm_zdr else None


def _normalise_usage(usage: Any) -> dict[str, Any] | None:
    if usage is None:
        return None
    if hasattr(usage, "model_dump"):
        return usage.model_dump(exclude_none=True)
    if isinstance(usage, dict):
        return usage
    return None


@retry(
    retry=retry_if_exception_type((httpx.HTTPError, RuntimeError)),
    stop=stop_after_attempt(2),
    wait=wait_exponential(multiplier=0.5, min=0.5, max=2),
    reraise=True,
)
async def complete(
    messages: Sequence[dict[str, str]],
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> LlmResult:
    if get_settings().cache_mode:
        return _cached_result(messages)

    settings = get_settings()
    client = get_client()
    try:
        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=list(messages),
            temperature=settings.llm_temperature if temperature is None else temperature,
            max_tokens=settings.llm_max_output_tokens if max_tokens is None else max_tokens,
            extra_headers=_extra_headers(),
        )
    except Exception as exc:  # openai.APIError and friends
        raise _as_provider_error(exc) from exc

    choice = response.choices[0] if response.choices else None
    return LlmResult(
        text=(choice.message.content or "") if choice else "",
        model=response.model or settings.llm_model,
        usage=_normalise_usage(response.usage),
        finish_reason=choice.finish_reason if choice else None,
    )


async def stream(
    messages: Sequence[dict[str, str]],
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> AsyncIterator[LlmChunk]:
    if get_settings().cache_mode:
        result = _cached_result(messages)
        for piece in _word_chunks(result.text):
            yield LlmChunk(text=piece)
            await asyncio.sleep(0.012)
        yield LlmChunk(usage=result.usage)
        return

    settings = get_settings()
    client = get_client()
    try:
        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=list(messages),
            temperature=settings.llm_temperature if temperature is None else temperature,
            max_tokens=settings.llm_max_output_tokens if max_tokens is None else max_tokens,
            stream=True,
            stream_options={"include_usage": True},
            extra_headers=_extra_headers(),
        )
    except Exception as exc:
        raise _as_provider_error(exc) from exc

    try:
        async for event in response:
            if event.usage is not None:
                yield LlmChunk(usage=_normalise_usage(event.usage))
            if not event.choices:
                continue
            choice = event.choices[0]
            delta = choice.delta
            text = getattr(delta, "content", None)
            if text:
                yield LlmChunk(text=text)
            if choice.finish_reason:
                yield LlmChunk(finish_reason=choice.finish_reason)
    except Exception as exc:
        raise _as_provider_error(exc) from exc


async def probe_completion(api_key: str | None = None) -> LlmResult:
    """Send a minimal completion to confirm the key can actually generate."""
    settings = get_settings()
    api_key = settings.api_key if api_key is None else api_key
    if not api_key:
        raise ProviderError("No API key configured.")
    client = _client(settings.llm_base_url.rstrip("/"), api_key, settings.llm_timeout_seconds)
    try:
        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": "Reply with the single word: ok"}],
            temperature=0,
            max_tokens=5,
            extra_headers=_extra_headers(),
        )
    except Exception as exc:
        raise _as_provider_error(exc) from exc
    choice = response.choices[0] if response.choices else None
    return LlmResult(
        text=(choice.message.content or "") if choice else "",
        model=response.model or settings.llm_model,
        usage=_normalise_usage(response.usage),
        finish_reason=choice.finish_reason if choice else None,
    )


def _as_provider_error(exc: Exception) -> ProviderError:
    status = getattr(exc, "status_code", None)
    code = None
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict):
            code = error.get("code")
    message = str(exc)
    if code == "upgrade_required":
        message = (
            "403 upgrade_required: this plan cannot use the Provider API. "
            "Upgrade to GOAT/Pro/Max/Team/Provider."
        )
    return ProviderError(message, status_code=status, code=code)


# --- Recorded-answer mode -----------------------------------------------------------
# Used for offline demos and the test suite. Keyed on the question text plus the
# retrieved evidence, so a cached answer stays tied to the evidence it was written
# against; if the knowledge base changes, the key misses and the test fails loudly
# instead of silently asserting on stale text.


def cache_key(messages: Sequence[dict[str, str]]) -> str:
    """Cache slot for a prompt. Shared by the runtime and the fixture recorder."""
    user_turn = next(
        (m["content"] for m in reversed(messages) if m.get("role") == "user"), ""
    )
    evidence = next(
        (
            m["content"]
            for m in messages
            if m.get("role") == "system" and "RETRIEVED EVIDENCE" in m.get("content", "")
        ),
        "",
    )
    return cache_key_for(user_turn, evidence)


def cache_key_for(turn_text: str, evidence_text: str = "") -> str:
    digest = hashlib.sha256()
    digest.update(turn_text.strip().encode("utf-8"))
    digest.update(b"\x00")
    digest.update(evidence_text.strip().encode("utf-8"))
    return digest.hexdigest()[:24]


def _cached_result(messages: Sequence[dict[str, str]]) -> LlmResult:
    settings = get_settings()
    path = settings.cache_path / f"{cache_key(messages)}.json"
    if not path.exists():
        raise ProviderError(
            "LLM_MODE=cache but no recorded answer matches this prompt "
            f"(expected {path.name}). Re-record fixtures with "
            "`python scripts/record_fixtures.py` or run with LLM_MODE=live.",
            code="cache_miss",
        )
    payload = json.loads(path.read_text(encoding="utf-8"))
    return LlmResult(
        text=payload.get("text", ""),
        model=payload.get("model", settings.llm_model),
        usage=payload.get("usage"),
        finish_reason="stop",
    )


def _word_chunks(text: str, group: int = 2) -> list[str]:
    parts = text.split(" ")
    out: list[str] = []
    for index in range(0, len(parts), group):
        piece = " ".join(parts[index : index + group])
        out.append(piece if index + group >= len(parts) else piece + " ")
    return out

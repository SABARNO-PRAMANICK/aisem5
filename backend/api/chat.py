"""Chat endpoints: buffered JSON, streaming SSE, and session clearing."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from backend.core import guardrails
from backend.core.chat_service import complete, prepare, stream
from backend.core.llm import ProviderError
from backend.core.sessions import get_store
from backend.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api", tags=["chat"])


def _enforce_rate_limit(request: Request) -> None:
    decision = guardrails.check_rate_limit(guardrails.client_key(request))
    if not decision.allowed:
        raise HTTPException(
            status_code=429,
            detail=(
                "Too many requests. "
                f"Try again in about {max(1, int(decision.retry_after))} seconds."
            ),
            headers={"Retry-After": str(max(1, int(decision.retry_after)))},
        )


@router.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, request: Request) -> ChatResponse:
    _enforce_rate_limit(request)
    prepared = prepare(payload.session_id, payload.message)
    try:
        outcome = await complete(prepared)
    except ProviderError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"The language model request failed: {exc}",
        ) from exc
    return ChatResponse(**outcome)


def _sse(event: dict[str, Any]) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.post("/chat/stream")
async def chat_stream(payload: ChatRequest, request: Request) -> StreamingResponse:
    _enforce_rate_limit(request)

    async def generator() -> AsyncIterator[str]:
        try:
            prepared = prepare(payload.session_id, payload.message)
            async for event in stream(prepared):
                yield _sse(event)
        except ProviderError as exc:
            yield _sse(
                {
                    "type": "error",
                    "code": "provider_error",
                    "message": f"The language model request failed: {exc}",
                }
            )
        except Exception as exc:  # never leak a stack trace to the browser
            yield _sse(
                {
                    "type": "error",
                    "code": "internal_error",
                    "message": f"Something went wrong while answering: {exc.__class__.__name__}",
                }
            )

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.delete("/session/{session_id}")
async def clear_session(session_id: str) -> dict[str, Any]:
    cleared = get_store().clear(session_id)
    return {"cleared": cleared}

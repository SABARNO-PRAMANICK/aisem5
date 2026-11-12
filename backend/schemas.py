"""Pydantic request/response models for the HTTP API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class SourceOut(BaseModel):
    n: int
    id: str
    title: str
    publisher: str | None = None
    url: str | None = None
    category: str | None = None
    section: str | None = None
    page: int | None = None
    trust_level: str | None = None
    last_verified: str | None = None


class ChatMeta(BaseModel):
    in_scope: bool = True
    abstained: bool = False
    retrieval_ms: int = 0
    llm_ms: int = 0
    model: str = ""
    usage: dict[str, Any] | None = None
    blocked: str | None = None
    citations: dict[str, Any] | None = None
    truncated: bool = False
    finish_reason: str | None = None


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str = Field(min_length=1)


class ChatResponse(BaseModel):
    session_id: str
    message_id: str
    answer: str
    sources: list[SourceOut] = Field(default_factory=list)
    meta: ChatMeta = Field(default_factory=ChatMeta)


class FeedbackRequest(BaseModel):
    session_id: str
    message_id: str
    rating: Literal["up", "down"]
    reason: str | None = Field(default=None, max_length=500)


class SourceDoc(BaseModel):
    id: str
    title: str
    publisher: str | None = None
    url: str | None = None
    category: str | None = None
    trust_level: str | None = None
    published_date: str | None = None
    chunks: int = 0
    ingested_at: str | None = None

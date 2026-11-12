"""PrivacyPal FastAPI application."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api import chat, meta
from backend.config import get_settings

VERSION = "1.0.0"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Heavy resources (vector store, BM25 index, embedding model) load lazily on first use.
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="PrivacyPal API",
        description="AI-powered digital privacy awareness assistant (RAG over official sources).",
        version=VERSION,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(meta.router)
    app.include_router(chat.router)

    @app.get("/")
    async def root() -> dict[str, str]:
        return {
            "name": "PrivacyPal API",
            "version": VERSION,
            "docs": "/docs",
            "model": settings.llm_model,
            "health": "/api/health",
        }

    return app


app = create_app()

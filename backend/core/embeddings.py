"""Embedding providers.

The Command Code Provider API serves chat completions only, so the default is a
local ONNX model (fastembed). An OpenAI-compatible embeddings implementation is
available if a key with embeddings access is configured later.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
from typing import Protocol

from backend.config import ROOT_DIR, get_settings


class EmbeddingProvider(Protocol):
    name: str
    dimension: int

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class LocalEmbeddings:
    """Sentence embeddings via fastembed (ONNX, CPU). No PyTorch, no API cost."""

    def __init__(self, model_name: str):
        self.name = model_name
        self._model = None
        self._dimension: int | None = None

    def _ensure(self):
        if self._model is None:
            from fastembed import TextEmbedding

            cache_dir = ROOT_DIR / ".tools" / "models" / "fastembed"
            cache_dir.mkdir(parents=True, exist_ok=True)
            self._model = TextEmbedding(model_name=self.name, cache_dir=str(cache_dir))
            probe = next(iter(self._model.embed(["dimension probe"])))
            self._dimension = int(len(probe))

    @property
    def dimension(self) -> int:
        if self._dimension is None:
            self._ensure()
        return int(self._dimension or 0)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        self._ensure()
        values = list(texts)
        if not values:
            return []
        vectors = list(self._model.embed(values, batch_size=32))
        return [[float(x) for x in vector] for vector in vectors]

    def embed_query(self, text: str) -> list[float]:
        self._ensure()
        try:
            vectors = list(self._model.query_embed([text]))
        except (AttributeError, NotImplementedError):
            vectors = list(self._model.embed([text]))
        return [float(x) for x in vectors[0]]


class OpenAIEmbeddings:
    """Optional path if an embeddings-capable OpenAI key is available."""

    def __init__(self, api_key: str, base_url: str | None, model: str):
        from openai import OpenAI

        self.name = model
        self._client = OpenAI(api_key=api_key, base_url=base_url)
        self._model = model
        self._dimension = 1536

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        values = list(texts)
        if not values:
            return []
        response = self._client.embeddings.create(model=self._model, input=values)
        return [item.embedding for item in response.data]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


@lru_cache(maxsize=1)
def get_embedding_provider() -> EmbeddingProvider:
    settings = get_settings()
    if settings.embedding_provider.lower() == "openai":
        api_key = settings.api_key
        if not api_key:
            raise RuntimeError("EMBEDDING_PROVIDER=openai requires an API key.")
        return OpenAIEmbeddings(api_key, settings.llm_base_url, settings.embedding_model)
    return LocalEmbeddings(settings.embedding_model)

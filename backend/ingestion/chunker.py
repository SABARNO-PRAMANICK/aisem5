"""Section-aware, token-based chunking."""

from __future__ import annotations

from dataclasses import dataclass

from backend.ingestion.loaders import LoadedDocument

_encoding = None


def encoding():
    global _encoding
    if _encoding is None:
        import tiktoken

        _encoding = tiktoken.get_encoding("cl100k_base")
    return _encoding


def count_tokens(text: str) -> int:
    return len(encoding().encode(text, disallowed_special=()))


@dataclass
class Chunk:
    text: str
    section: str | None
    page: int | None
    order: int


def split_text(text: str, max_tokens: int, overlap_tokens: int) -> list[str]:
    """Split on token windows, trimming to a sentence boundary where possible."""
    enc = encoding()
    token_ids = enc.encode(text, disallowed_special=())
    if len(token_ids) <= max_tokens:
        return [text.strip()]

    max_tokens = max(64, max_tokens)
    overlap_tokens = max(0, min(overlap_tokens, max_tokens // 2))
    stride = max(1, max_tokens - overlap_tokens)

    pieces: list[str] = []
    start = 0
    while start < len(token_ids):
        window = token_ids[start : start + max_tokens]
        piece = enc.decode(window).strip()
        at_end = start + max_tokens >= len(token_ids)
        if not at_end:
            for separator in (". ", "? ", "! ", "\n\n", "\n"):
                cut = piece.rfind(separator)
                if cut > len(piece) * 0.6:
                    piece = piece[: cut + len(separator)].strip()
                    break
        if len(piece) > 20:
            pieces.append(piece)
        if at_end:
            break
        start += stride
    return pieces


def chunk_document(
    document: LoadedDocument,
    *,
    max_tokens: int = 600,
    overlap_tokens: int = 100,
    min_tokens: int = 8,
) -> list[Chunk]:
    """Group consecutive blocks that share a section/page, then split by tokens."""
    groups: list[tuple[tuple[str | None, int | None], list[str]]] = []
    for block in document.blocks:
        key = (block.section, block.page)
        if groups and groups[-1][0] == key:
            groups[-1][1].append(block.text)
        else:
            groups.append((key, [block.text]))

    chunks: list[Chunk] = []
    order = 0
    seen: set[str] = set()

    for (section, page), texts in groups:
        joined = "\n\n".join(t for t in texts if t.strip())
        if not joined.strip():
            continue

        prefix = document.title
        if section and section.strip() and section.strip().lower() != document.title.strip().lower():
            prefix = f"{document.title} — {section.strip()}"

        prefix_tokens = count_tokens(prefix) if prefix else 0
        budget = max(128, max_tokens - prefix_tokens)

        for piece in split_text(joined, budget, overlap_tokens):
            if count_tokens(piece) < min_tokens:
                continue
            body = f"{prefix}\n{piece}" if prefix else piece
            fingerprint = " ".join(body.lower().split())
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            chunks.append(Chunk(text=body, section=section, page=page, order=order))
            order += 1

    return chunks

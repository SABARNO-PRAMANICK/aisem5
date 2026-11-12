"""Citation handling.

The model is asked to cite with [n] markers only. Real titles, publishers and URLs
always come from retrieval metadata, never from generated text, so an invented
URL cannot reach the user through the sources panel.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

MARKER = re.compile(r"\[(\d{1,2})\]")
URL = re.compile(r"https?://[^\s<>\"')\]`]+", re.IGNORECASE)
# A code span or fenced block. The model legitimately shows URL *shapes* there
# (e.g. `https://bank.example/login`), which are illustrations, not citations.
CODE_SPAN = re.compile(r"```[\s\S]*?```|`[^`\n]*`")
KNOWN_YES_NO = re.compile(r"\[\s*\d+\s*\]")


def extract_markers(answer: str) -> list[int]:
    seen: list[int] = []
    for match in MARKER.finditer(answer):
        value = int(match.group(1))
        if value not in seen:
            seen.append(value)
    return seen


def strip_unknown_markers(answer: str, valid_count: int) -> tuple[str, list[int]]:
    """Remove markers with no matching source so the text never cites nothing."""
    removed: list[int] = []

    def replace(match: re.Match[str]) -> str:
        value = int(match.group(1))
        if 1 <= value <= valid_count:
            return match.group(0)
        removed.append(value)
        return ""

    cleaned = MARKER.sub(replace, answer)
    cleaned = re.sub(r"[ \t]+([.,;:])", r"\1", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned.strip(), removed


def _host(url: str) -> str:
    """Bare host of a URL, lowercased, without scheme, port or path."""
    rest = re.sub(r"^https?://", "", url, flags=re.I)
    host = re.split(r"[/?#]", rest, maxsplit=1)[0]
    return re.sub(r":\d+$", "", host).lower()


# Trailing characters that belong to prose or markdown, not to the URL. Without this
# a bolded link "https://example.gov**" failed the host check and was stripped.
URL_TRIM = ".,;:*_~'\""


def _clean_url(url: str) -> str:
    return url.rstrip(URL_TRIM)


def strip_unverified_urls(
    answer: str,
    allowed_urls: Iterable[str],
    grounded: set[str] | None = None,
) -> tuple[str, list[str]]:
    """Drop bare URLs the model produced that are not grounded in the sources.

    Code spans are left alone: an illustrative URL shape (`https://bank.example/login`)
    is part of an explanation, not a citation. Stripping it corrupted the sentence
    that was teaching the reader how to read a URL.
    """
    allowed = {url.rstrip("/") for url in allowed_urls if url}
    allowed_hosts = {_host(url) for url in allowed}
    extra = grounded or set()
    removed: list[str] = []

    code_spans: list[str] = []

    def stash(match: re.Match[str]) -> str:
        code_spans.append(match.group(0))
        return f"\x00CODE{len(code_spans) - 1}\x00"

    protected = CODE_SPAN.sub(stash, answer)

    def replace(match: re.Match[str]) -> str:
        candidate = _clean_url(match.group(0))
        host = _host(candidate)
        if (
            candidate.rstrip("/") in allowed
            or (host and host in allowed_hosts)
            or candidate.rstrip("/") in extra
            or (host and host in extra)
        ):
            return match.group(0)
        removed.append(candidate)
        return "(see cited source)"

    cleaned = URL.sub(replace, protected)

    for index, span in enumerate(code_spans):
        cleaned = cleaned.replace(f"\x00CODE{index}\x00", span)
    return cleaned, removed


def validate(
    answer: str,
    sources: list[dict[str, Any]],
    evidence_text: str = "",
) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    """Clean an answer and return every source it may reference.

    All retrieved sources are returned rather than only the cited ones: if an answer
    cites [1] and [2] but the response carried only one card, [2] becomes unclickable.
    Keeping the full retrieved set preserves marker-to-source numbering, and `cited`
    records which numbers the answer actually used.

    A URL is accepted if it is one of the retrieved source URLs *or* it appears inside
    the retrieved evidence. The second rule matters: a source document often contains
    the canonical link in its body (the CERT-In handbook prints cybercrime.gov.in), and
    the model quoting that link is grounded, not inventing.
    """
    allowed_urls = [str(s["url"]) for s in sources if s.get("url")]
    grounded = set()
    for url in URL.findall(evidence_text or ""):
        cleaned_url = _clean_url(url)
        grounded.add(cleaned_url)
        host = _host(cleaned_url)
        if host:
            grounded.add(host)

    cleaned, bad_markers = strip_unknown_markers(answer, len(sources))
    cleaned, bad_urls = strip_unverified_urls(cleaned, allowed_urls, grounded)
    markers = extract_markers(cleaned)
    report = {
        "markers": markers,
        "dropped_markers": bad_markers,
        "dropped_urls": bad_urls,
        "citation_count": len(markers),
        "cited": [n for n in markers if 1 <= n <= len(sources)],
        "unused": [s["n"] for s in sources if s["n"] not in markers],
    }
    return cleaned, sources, report

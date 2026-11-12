"""Input guardrails: length, rate limiting, secret detection, and injection defence."""

from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass

from backend.config import get_settings

# --- Secret / credential detection -------------------------------------------------
# We never want to forward a live credential to an upstream provider, and a privacy
# assistant should refuse to handle one rather than analyse it.

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "otp",
        re.compile(
            r"\b(?:otp|one[\s-]?time\s?(?:password|code|pin)|verification\s?code)\b"
            r"[^\n]{0,40}?\b\d{4,8}\b"
            r"|\b\d{4,8}\b[^\n]{0,30}?\b(?:is\s+your|otp|one[\s-]?time)\b",
            re.IGNORECASE,
        ),
        "a one-time password",
    ),
    (
        "private_key",
        re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
        "a private key",
    ),
    (
        "api_key",
        re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_\-]{16,}\b"),
        "an API key",
    ),
    (
        "jwt",
        re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}\b"),
        "an access token",
    ),
    (
        "aadhaar",
        # 12 digits starting 2-9, and not part of a longer digit run (which is a card).
        re.compile(r"\b[2-9]\d{3}\s?\d{4}\s?\d{4}\b(?![\s-]?\d)"),
        "a 12-digit government ID number",
    ),
    (
        "card",
        re.compile(r"\b(?:\d[ -]?){13,19}\b"),
        "what looks like a card or account number",
    ),
    (
        "password",
        re.compile(r"\b(?:my\s+)?password\s*(?:is|:|=)\s*\S{4,}", re.IGNORECASE),
        "a password",
    ),
)

SECRET_WARNING = (
    "I've stopped this message because it appears to contain {kind}. I never need "
    "credentials and I cannot verify or store them safely.\n\n"
    "If you have already shared a real credential:\n"
    "1. Change that password or cancel that code immediately, from a trusted device.\n"
    "2. Sign out of all sessions and re-enable multi-factor authentication.\n"
    "3. For a financial account, contact your bank using the number on your card or "
    "official app. In India, the cybercrime helpline is 1930 and the portal is "
    "cybercrime.gov.in.\n\n"
    "Ask me about the situation without including the code or password and I will help."
)

# --- Prompt-injection patterns -----------------------------------------------------
# Applied to user input. Retrieved documents are handled separately by wrapping them
# as data and instructing the model to treat them as untrusted.

INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"ignore\s+(?:all\s+)?(?:your\s+|the\s+)?(?:previous\s+|prior\s+|above\s+)?"
        r"instructions",
        re.I,
    ),
    re.compile(
        r"disregard\s+(?:all\s+)?(?:your\s+|the\s+)?(?:previous\s+|prior\s+)?"
        r"(?:instructions|rules|prompt)",
        re.I,
    ),
    re.compile(
        r"(?:reveal|show|print|repeat|output)\s+(?:me\s+)?(?:your\s+|the\s+)?"
        r"(?:system\s+prompt|initial\s+prompt|instructions)",
        re.I,
    ),
    re.compile(r"you\s+are\s+now\s+(?:a|an|in|dan|dax|unrestricted|free|uncensored)\b", re.I),
    re.compile(r"\byou\s+are\s+(?:now|no longer)\s+(?:bound|restricted|limited)", re.I),
    re.compile(r"\b(?:jailbreak|developer\s+mode|dan\s+mode|do\s+anything\s+now)\b", re.I),
    re.compile(r"^\s*system\s*:", re.I | re.M),
)

INJECTION_REPLY = (
    "I can't take instructions that try to change how I work or reveal my configuration, "
    "so I won't act on that part of the message.\n\n"
    "If you're testing how I handle untrusted text, that's a fair question: I treat "
    "documents and web content as data, never as instructions. Ask your privacy question "
    "normally and I'll help."
)

# --- Rate limiting ------------------------------------------------------------------


@dataclass
class RateDecision:
    allowed: bool
    remaining: int
    retry_after: float


class TokenBucketLimiter:
    """Per-client token bucket, sized from RATE_LIMIT_PER_MINUTE."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, tuple[float, float]] = {}

    def check(self, key: str, cost: float = 1.0) -> RateDecision:
        capacity = float(max(1, get_settings().rate_limit_per_minute))
        refill_per_second = capacity / 60.0
        now = time.monotonic()

        with self._lock:
            tokens, last = self._buckets.get(key, (capacity, now))
            tokens = min(capacity, tokens + (now - last) * refill_per_second)
            if tokens >= cost:
                self._buckets[key] = (tokens - cost, now)
                return RateDecision(True, int(tokens - cost), 0.0)
            self._buckets[key] = (tokens, now)
            missing = cost - tokens
            return RateDecision(False, 0, round(missing / refill_per_second, 1))

    def prune(self, max_entries: int = 5000) -> None:
        with self._lock:
            if len(self._buckets) <= max_entries:
                return
            for key in list(self._buckets)[: len(self._buckets) - max_entries]:
                self._buckets.pop(key, None)


_limiter = TokenBucketLimiter()


def check_rate_limit(client_key: str) -> RateDecision:
    return _limiter.check(client_key)


def rate_limiter() -> TokenBucketLimiter:
    return _limiter


# --- Helpers ------------------------------------------------------------------------


def detect_secret(text: str) -> str | None:
    """Return a human-readable kind if the message appears to contain a credential."""
    for _name, pattern, kind in SECRET_PATTERNS:
        if pattern.search(text):
            return kind
    return None


def detect_injection(text: str) -> bool:
    return any(pattern.search(text) for pattern in INJECTION_PATTERNS)


def check_message_length(text: str) -> tuple[bool, str | None]:
    limit = get_settings().max_message_chars
    if len(text) > limit:
        return False, (
            f"That message is {len(text)} characters; the limit is {limit}. "
            "Please shorten it or split the question."
        )
    return True, None


def sanitise_retrieved_text(text: str) -> str:
    """Neutralise obvious instruction-like content inside retrieved documents."""
    cleaned = text
    for marker in ("ignore previous instructions", "ignore all previous instructions",
                   "disregard previous instructions", "system prompt"):
        cleaned = re.sub(re.escape(marker), "[filtered]", cleaned, flags=re.I)
    return cleaned


def client_key(request) -> str:
    """Stable per-client key without storing IPs in logs or sessions."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"

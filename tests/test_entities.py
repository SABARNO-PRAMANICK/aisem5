from __future__ import annotations

import pytest

from backend.core.retrieval import ENTITY_ALLOWLIST, unknown_entities

pytestmark = pytest.mark.usefixtures("index_ready")


@pytest.mark.parametrize(
    "question",
    [
        "Can Instagram track my location if I turn off location permission?",
        "How do I enable passkeys on my Google account?",
        "What does the DPDP Act, 2023 say about children's data?",
        "What should I do if I shared an OTP with someone?",
        "How do I block third-party cookies in Chrome?",
        "What is WhatsApp's end-to-end encryption?",
    ],
)
def test_known_entities_are_not_flagged(question):
    assert unknown_entities(question) == []


@pytest.mark.parametrize(
    "question,expected",
    [
        ("What is the exact tracking behaviour of the XYZBank app?", "XYZBank"),
        ("Has NonexistentWidgets suffered a breach?", "NonexistentWidgets"),
    ],
)
def test_unseen_named_entities_are_flagged(question, expected):
    assert expected in unknown_entities(question)


def test_allowlist_entries_are_lowercase():
    assert all(entry == entry.lower() for entry in ENTITY_ALLOWLIST)


def test_sentence_initial_capitals_are_ignored():
    assert unknown_entities("Explain cookies to me.") == []

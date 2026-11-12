from __future__ import annotations

from backend.core.citations import (
    extract_markers,
    strip_unknown_markers,
    strip_unverified_urls,
    validate,
)

SOURCES = [
    {"n": 1, "id": "a", "title": "Source A", "url": "https://example.gov/a"},
    {"n": 2, "id": "b", "title": "Source B", "url": "https://example.gov/b"},
]


def test_extract_markers_is_ordered_and_unique():
    assert extract_markers("Uses [2] then [1] then [2] again") == [2, 1]


def test_unknown_markers_are_removed():
    cleaned, removed = strip_unknown_markers("Fact [1] and invented [7]", valid_count=2)
    assert "[7]" not in cleaned
    assert "[1]" in cleaned
    assert removed == [7]


def test_invented_urls_are_stripped():
    answer = "See https://evil.example/phish and https://example.gov/a for details."
    cleaned, removed = strip_unverified_urls(answer, [s["url"] for s in SOURCES])
    assert "evil.example" not in cleaned
    assert "https://example.gov/a" in cleaned
    assert removed == ["https://evil.example/phish"]


def test_code_spans_showing_url_shapes_are_left_alone():
    """The model legitimately illustrates URL structure when teaching link-checking."""
    answer = (
        "Check the address, for example `https://bank.example/login`, "
        "before entering anything [1]."
    )
    cleaned, removed = strip_unverified_urls(answer, [s["url"] for s in SOURCES])
    assert "`https://bank.example/login`" in cleaned
    assert removed == []


def test_fenced_code_blocks_are_left_alone():
    answer = "```\ncurl https://api.example.test/v1/models\n```\nSee [1]."
    cleaned, removed = strip_unverified_urls(answer, [s["url"] for s in SOURCES])
    assert "api.example.test" in cleaned
    assert removed == []


def test_url_on_a_verified_host_with_a_different_path_is_kept():
    answer = "Details at https://example.gov/a/deeper-page for more."
    cleaned, removed = strip_unverified_urls(answer, [s["url"] for s in SOURCES])
    assert "https://example.gov/a/deeper-page" in cleaned
    assert removed == []


def test_url_quoted_from_the_evidence_text_is_kept():
    """A source document often prints the canonical link; quoting it is grounded."""
    evidence = "Report the fraud at https://www.cybercrime.gov.in and call 1930."
    answer = "Report it at https://www.cybercrime.gov.in [1]."
    cleaned, used, report = validate(answer, SOURCES, evidence)
    assert "https://www.cybercrime.gov.in" in cleaned
    assert report["dropped_urls"] == []


def test_url_not_in_sources_or_evidence_is_still_stripped():
    evidence = "Report the fraud at https://www.cybercrime.gov.in and call 1930."
    answer = "See https://evil.example/steal for details [1]."
    cleaned, used, report = validate(answer, SOURCES, evidence)
    assert "evil.example" not in cleaned
    assert report["dropped_urls"] == ["https://evil.example/steal"]


def test_validate_keeps_all_sources_so_every_marker_resolves():
    """Numbering must stay stable: [2] has to resolve even if [1] is also cited."""
    cleaned, used, report = validate("Answer citing [1] and [2].", SOURCES)
    assert [s["n"] for s in used] == [1, 2]
    assert report["citation_count"] == 2
    assert report["cited"] == [1, 2]
    assert report["dropped_markers"] == []


def test_validate_reports_unused_sources():
    _, used, report = validate("Answer citing [2] only.", SOURCES)
    assert len(used) == 2
    assert report["cited"] == [2]
    assert report["unused"] == [1]


def test_validate_without_markers_reports_none_cited():
    _, used, report = validate("An answer with no markers.", SOURCES)
    assert len(used) == 2
    assert report["markers"] == []
    assert report["cited"] == []


def test_validate_strips_marker_pointing_past_source_list():
    cleaned, used, report = validate("Claim [9].", SOURCES)
    assert "[9]" not in cleaned
    assert report["dropped_markers"] == [9]
    assert len(used) == 2

"""Document loaders: PDF, HTML, DOCX, Markdown and plain text.

Each loader produces a list of blocks that carry page numbers and the nearest
heading, so citations can point at a page or section rather than a whole file.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

WHITESPACE = re.compile(r"[ \t\u00a0]+")
MANY_NEWLINES = re.compile(r"\n{3,}")
CONTROL = re.compile(r"[\u0000-\u0008\u000b\u000c\u000e-\u001f\u200b\u200c\u200d\ufeff]")

# Gazette/statute layout: "33. (1) If the Board determines ..." at the start of a line.
# Requires a capitalised word after the number so page numbers and list items are skipped.
STATUTE_SECTION = re.compile(r"^\s*(\d{1,3})\.\s+\(?\d?\)?\s*[A-Z]")


@dataclass
class Block:
    text: str
    page: int | None = None
    section: str | None = None


@dataclass
class LoadedDocument:
    title: str
    blocks: list[Block] = field(default_factory=list)
    page_count: int | None = None
    source_type: str = "txt"

    @property
    def text(self) -> str:
        return "\n\n".join(block.text for block in self.blocks if block.text)

    @property
    def char_count(self) -> int:
        return len(self.text)


def clean_text(value: str) -> str:
    value = CONTROL.sub("", value or "")
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = WHITESPACE.sub(" ", value)
    value = MANY_NEWLINES.sub("\n\n", value)
    return value.strip()


def _dedupe(blocks: list[Block]) -> list[Block]:
    cleaned: list[Block] = []
    previous = None
    for block in blocks:
        text = clean_text(block.text)
        if not text:
            continue
        if previous == text:
            continue
        cleaned.append(Block(text=text, page=block.page, section=block.section))
        previous = text
    return cleaned


def load_path(path: Path, title: str | None = None) -> LoadedDocument:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        document = _load_pdf(path, title)
    elif suffix in {".html", ".htm"}:
        document = _load_html(path, title)
    elif suffix == ".docx":
        document = _load_docx(path, title)
    elif suffix in {".md", ".markdown"}:
        document = _load_markdown(path, title)
    else:
        document = _load_text(path, title)
    document.blocks = _dedupe(document.blocks)
    return document


def _split_statute_sections(text: str) -> list[tuple[str | None, str]]:
    """Split a statute page into (section number, text) parts.

    Returns the label separately so the caller can carry it across pages: a section
    that starts near the bottom of one page continues on the next, and those
    continuation lines have no heading of their own.
    """
    parts: list[tuple[str | None, list[str]]] = []
    current_label: str | None = None
    current: list[str] = []

    for line in text.splitlines():
        match = STATUTE_SECTION.match(line)
        if match:
            if current:
                parts.append((current_label, current))
            current_label = match.group(1)
            current = [line]
        else:
            current.append(line)
    if current:
        parts.append((current_label, current))

    out: list[tuple[str | None, str]] = []
    for label, lines in parts:
        body = "\n".join(lines).strip()
        if len(body) < 20:
            continue
        out.append((label, body))
    return out


STATUTE_BODY_MIN_SIZE = 9.0
STATUTE_NOISE = re.compile(
    r"GAZETTE\s+OF\s+INDIA|^\s*\[\s*PART\s|^\s*\d{1,3}\s*$|^\s*(?:SEC|S)\.?\s*\d*\s*\]",
    re.IGNORECASE,
)


def _statute_page_text(page) -> str:
    """Page text with gazette marginalia and running headers removed.

    Gazette pages set the body at ~10pt and side notes at ~8pt. PyMuPDF's plain text
    extraction interleaves the side notes into the sentence they happen to sit beside,
    producing text like "it may, after giving the Orders passed by Appellate Tribunal
    to be executable as decree." Filtering by font size keeps the statute legible, and
    the repeat header/footer lines are dropped separately.
    """
    data = page.get_text("dict")
    out_lines: list[str] = []
    for block in data.get("blocks", []):
        if block.get("type") != 0:
            continue
        block_lines: list[str] = []
        for line in block.get("lines", []):
            text = "".join(
                span["text"] for span in line.get("spans", [])
                if span.get("size", 0) >= STATUTE_BODY_MIN_SIZE
            )
            if text.strip() and not STATUTE_NOISE.search(text):
                block_lines.append(text)
        if block_lines:
            out_lines.append("\n".join(block_lines))
    return "\n".join(out_lines)


def _load_pdf(path: Path, title: str | None) -> LoadedDocument:
    import pymupdf

    blocks: list[Block] = []
    resolved_title = title

    with pymupdf.open(path) as pdf:
        metadata = pdf.metadata or {}
        if not resolved_title:
            resolved_title = (metadata.get("title") or "").strip() or path.stem

        page_texts = [page.get_text("text") or "" for page in pdf]
        page_count = pdf.page_count

        section_hits = sum(
            1 for text in page_texts for line in text.splitlines() if STATUTE_SECTION.match(line)
        )
        is_statute = section_hits >= 3

        if is_statute:
            page_texts = [_statute_page_text(page) for page in pdf]

    last_section: str | None = None
    for index, text in enumerate(page_texts, start=1):
        if is_statute:
            for label, body in _split_statute_sections(text):
                if label:
                    last_section = f"Section {label}"
                # A part without its own heading is the continuation of the section
                # that started on the previous page. Without carrying the label the
                # continuation became an untitled block, so Section 33 was cited from
                # a fragment that stopped mid-sentence.
                section = last_section
                if label:
                    numbered = f"[Section {label}] {body}"
                else:
                    # Continuation from the previous page: the section label is already
                    # carried in metadata, so repeating it mid-sentence only adds noise.
                    numbered = body
                blocks.append(Block(text=numbered, page=index, section=section))
            continue
        for paragraph in text.split("\n\n"):
            paragraph = paragraph.strip()
            if len(paragraph) >= 3:
                blocks.append(Block(text=paragraph, page=index))

    return LoadedDocument(
        title=resolved_title or path.stem,
        blocks=blocks,
        page_count=page_count,
        source_type="pdf",
    )


HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5"}
SKIP_TAGS = {"script", "style", "nav", "footer", "aside", "form", "noscript", "svg", "button", "iframe"}


def _load_html(path: Path, title: str | None) -> LoadedDocument:
    from bs4 import BeautifulSoup

    raw = path.read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(raw, "html.parser")

    resolved_title = title
    if not resolved_title:
        heading = soup.find("h1")
        resolved_title = clean_text(heading.get_text(" ", strip=True)) if heading else None
    if not resolved_title and soup.title:
        resolved_title = clean_text(soup.title.get_text(" ", strip=True))

    for tag in soup.find_all(SKIP_TAGS):
        tag.decompose()

    root = soup.find("main") or soup.find("article") or soup.body or soup
    blocks: list[Block] = []
    section: str | None = None

    for element in root.find_all(["h1", "h2", "h3", "h4", "h5", "p", "li", "td", "th", "pre", "blockquote"]):
        text = clean_text(element.get_text(" ", strip=True))
        if len(text) < 3:
            continue
        if element.name in HEADING_TAGS:
            section = text[:160]
        blocks.append(Block(text=text, section=section))

    if sum(len(b.text) for b in blocks) < 400:
        blocks = _trafilatura_fallback(raw)

    return LoadedDocument(
        title=resolved_title or path.stem,
        blocks=blocks,
        source_type="html",
    )


def _trafilatura_fallback(raw_html: str) -> list[Block]:
    try:
        import trafilatura

        extracted = trafilatura.extract(
            raw_html,
            include_comments=False,
            include_tables=True,
            favor_recall=True,
        )
    except Exception:
        extracted = None
    if not extracted:
        return []
    return [Block(text=part) for part in extracted.split("\n\n") if len(part.strip()) >= 3]


def _load_docx(path: Path, title: str | None) -> LoadedDocument:
    from docx import Document

    document = Document(str(path))
    blocks: list[Block] = []
    section: str | None = None
    for paragraph in document.paragraphs:
        text = clean_text(paragraph.text)
        if not text:
            continue
        style = (paragraph.style.name or "").lower()
        if style.startswith("heading") or style == "title":
            section = text[:160]
        blocks.append(Block(text=text, section=section))
    return LoadedDocument(title=title or path.stem, blocks=blocks, source_type="docx")


def _load_markdown(path: Path, title: str | None) -> LoadedDocument:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    blocks: list[Block] = []
    section: str | None = None
    buffer: list[str] = []

    def flush():
        nonlocal buffer
        text = clean_text("\n".join(buffer))
        if len(text) >= 3:
            blocks.append(Block(text=text, section=section))
        buffer = []

    for line in raw.splitlines():
        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            flush()
            section = clean_text(heading.group(2))[:160]
            continue
        if not line.strip():
            flush()
            continue
        buffer.append(line)
    flush()

    resolved = title
    if not resolved:
        first = raw.splitlines()[0] if raw.splitlines() else ""
        if first.startswith("#"):
            resolved = clean_text(first.lstrip("# "))
    return LoadedDocument(title=resolved or path.stem, blocks=blocks, source_type="markdown")


def _load_text(path: Path, title: str | None) -> LoadedDocument:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    blocks = [Block(text=part) for part in re.split(r"\n\s*\n", raw) if len(part.strip()) >= 3]
    return LoadedDocument(title=title or path.stem, blocks=blocks, source_type="text")

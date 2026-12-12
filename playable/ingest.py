"""Paper loading and text extraction (Worker A slice).

``load_paper(source)`` accepts:

* a local ``.txt`` / ``.md`` / ``.tex`` path,
* an arXiv id (``1203.6402``, optionally with a version suffix, or an
  old-style id such as ``hep-th/9901001``),
* an arXiv URL (``https://arxiv.org/abs/1203.6402`` and friends).

arXiv papers are fetched in two steps: metadata + abstract from the arXiv
API (``export.arxiv.org/api/query``), then full text from the arXiv HTML
rendering (``arxiv.org/html/...``, falling back to ar5iv). Responses are
cached under ``.cache/`` (gitignored). If the HTML full text is
unreachable the paper degrades honestly to abstract-only with an explicit
note section -- text is never fabricated. If even the API is unreachable
an ``OSError`` is raised rather than inventing a paper.

Stdlib only.
"""

from __future__ import annotations

import hashlib
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

__all__ = ["load_paper", "parse_arxiv_id"]

# Cache directory for arXiv responses (relative to the working directory,
# per CONTRACT.md). Tests may monkeypatch this.
CACHE_DIR = Path(".cache")

_USER_AGENT = "paper-to-playable/0.1 (Crazy Concepts #4; stdlib urllib)"
_FETCH_TIMEOUT = 20  # seconds

# New-style ids: 1203.6402 / 2401.00001v2 ; old-style: hep-th/9901001.
_ARXIV_ID_RE = re.compile(
    r"^(?:arXiv:)?(?P<id>(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?)$",
    re.IGNORECASE,
)
_ARXIV_URL_RE = re.compile(
    r"^https?://(?:www\.|export\.)?arxiv\.org/(?:abs|pdf|html)/"
    r"(?P<id>(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?)"
    r"(?:\.pdf)?(?:[/?#].*)?$",
    re.IGNORECASE,
)
_AR5IV_URL_RE = re.compile(
    r"^https?://ar5iv\.labs\.arxiv\.org/html/"
    r"(?P<id>(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?)"
    r"(?:[/?#].*)?$",
    re.IGNORECASE,
)


def parse_arxiv_id(source: str) -> str | None:
    """Return the bare arXiv id (version suffix stripped) or ``None``.

    Accepts a bare id, an ``arXiv:``-prefixed id, or an arXiv/ar5iv URL.
    Anything else (e.g. a file path) returns ``None``.
    """
    if not isinstance(source, str):
        return None
    text = source.strip()
    for pattern in (_ARXIV_URL_RE, _AR5IV_URL_RE, _ARXIV_ID_RE):
        match = pattern.match(text)
        if match:
            return re.sub(r"v\d+$", "", match.group("id"))
    return None


def load_paper(source: str) -> dict:
    """Load a paper from a file path, arXiv id, or arXiv URL.

    Returns the Paper dict described in CONTRACT.md. Raises
    ``FileNotFoundError`` for a missing file, ``ValueError`` for an
    unsupported file type, and ``OSError`` when arXiv metadata cannot be
    fetched at all.
    """
    arxiv_id = parse_arxiv_id(source)
    if arxiv_id is not None:
        return _load_arxiv(arxiv_id)

    path = Path(source).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"paper file not found: {source}")
    suffix = path.suffix.lower()
    if suffix not in {".txt", ".md", ".markdown", ".tex"}:
        raise ValueError(
            f"unsupported paper file type {suffix!r} (expected .txt, .md or .tex): {source}"
        )
    raw = path.read_text(encoding="utf-8", errors="replace")
    if suffix == ".tex":
        return _parse_tex(raw, source_ref=str(path))
    return _parse_plain(raw, source_ref=str(path), markdown=suffix in {".md", ".markdown"})


# --------------------------------------------------------------------------
# arXiv fetching
# --------------------------------------------------------------------------


def _fetch_url(url: str) -> str:
    """Fetch *url* as text. Isolated so tests can stub the network."""
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(request, timeout=_FETCH_TIMEOUT) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def _get_url(url: str) -> str:
    """Fetch *url*, serving/storing a copy under ``CACHE_DIR`` when possible.

    Cache failures never mask a successful fetch, and failed fetches are
    never cached.
    """
    cache_file = CACHE_DIR / (hashlib.sha256(url.encode("utf-8")).hexdigest() + ".txt")
    try:
        if cache_file.is_file():
            return cache_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        pass
    text = _fetch_url(url)
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(text, encoding="utf-8")
    except OSError:
        pass
    return text


def _load_arxiv(arxiv_id: str) -> dict:
    api_url = f"https://export.arxiv.org/api/query?id_list={arxiv_id}"
    try:
        feed = _get_url(api_url)
    except (urllib.error.URLError, OSError) as exc:
        raise OSError(
            f"could not reach the arXiv API for {arxiv_id} ({exc}); "
            "no paper text was fabricated"
        ) from exc
    meta = _parse_arxiv_feed(feed, arxiv_id)

    sections: list[dict] = []
    if meta["abstract"]:
        sections.append({"heading": "Abstract", "text": meta["abstract"]})

    full_sections = _fetch_arxiv_html_sections(arxiv_id)
    if full_sections:
        # The HTML rendering usually repeats the abstract; keep ours once.
        for section in full_sections:
            if section["heading"].strip().lower() == "abstract" and meta["abstract"]:
                continue
            sections.append(section)
    else:
        sections.append(
            {
                "heading": "Note",
                "text": (
                    "Full text unavailable: the arXiv HTML rendering could not "
                    "be retrieved, so this paper is abstract-only. No text has "
                    "been fabricated."
                ),
            }
        )

    return {
        "title": meta["title"],
        "authors": meta["authors"],
        "abstract": meta["abstract"],
        "year": meta["year"],
        "source_type": "arxiv",
        "source_ref": arxiv_id,
        "url": f"https://arxiv.org/abs/{arxiv_id}",
        "sections": sections,
        "full_text": _join_sections(meta["title"], sections),
    }


def _parse_arxiv_feed(feed: str, arxiv_id: str) -> dict:
    """Parse the Atom feed returned by the arXiv API."""
    try:
        root = ET.fromstring(feed)
    except ET.ParseError as exc:
        raise OSError(f"arXiv API returned unparsable data for {arxiv_id}") from exc
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    entry = root.find("atom:entry", ns)
    if entry is None:
        raise OSError(f"arXiv API returned no entry for {arxiv_id} (unknown id?)")

    def text_of(tag: str) -> str:
        element = entry.find(f"atom:{tag}", ns)
        if element is None or element.text is None:
            return ""
        return " ".join(element.text.split())

    title = text_of("title")
    abstract = text_of("summary")
    authors = [
        " ".join(name.text.split())
        for name in entry.findall("atom:author/atom:name", ns)
        if name.text and name.text.strip()
    ]
    year = None
    published = text_of("published")
    year_match = re.match(r"(\d{4})", published)
    if year_match:
        year = int(year_match.group(1))
    if not title and not abstract:
        raise OSError(f"arXiv API returned an empty entry for {arxiv_id}")
    return {"title": title, "authors": authors, "abstract": abstract, "year": year}


def _fetch_arxiv_html_sections(arxiv_id: str) -> list[dict]:
    """Best-effort full text from arXiv HTML / ar5iv; ``[]`` if unreachable."""
    for url in (
        f"https://arxiv.org/html/{arxiv_id}",
        f"https://ar5iv.labs.arxiv.org/html/{arxiv_id}",
    ):
        try:
            html = _get_url(url)
        except (urllib.error.URLError, OSError):
            continue
        sections = _html_to_sections(html)
        total = sum(len(section["text"]) for section in sections)
        # An error/landing page yields little prose; treat it as unavailable
        # rather than passing it off as the paper's full text.
        if total >= 400:
            return sections
    return []


class _HTMLSectionExtractor(HTMLParser):
    """Collect (is_heading, text) blocks from an HTML paper rendering."""

    _SKIP = {"script", "style", "nav", "header", "footer", "noscript"}
    _HEADINGS = {"h1", "h2", "h3", "h4"}
    _BLOCKS = {"p", "li", "blockquote", "figcaption", "td"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[tuple[bool, str]] = []
        self._skip_depth = 0
        self._current: list[str] | None = None
        self._current_is_heading = False

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip_depth += 1
        elif self._skip_depth == 0 and (tag in self._HEADINGS or tag in self._BLOCKS):
            self._flush()
            self._current = []
            self._current_is_heading = tag in self._HEADINGS

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skip_depth > 0:
            self._skip_depth -= 1
        elif self._skip_depth == 0 and (tag in self._HEADINGS or tag in self._BLOCKS):
            self._flush()

    def handle_data(self, data):
        if self._skip_depth == 0 and self._current is not None:
            self._current.append(data)

    def _flush(self):
        if self._current is not None:
            text = " ".join("".join(self._current).split())
            if text:
                self.blocks.append((self._current_is_heading, text))
        self._current = None


def _html_to_sections(html: str) -> list[dict]:
    extractor = _HTMLSectionExtractor()
    try:
        extractor.feed(html)
        extractor.close()
    except Exception:  # malformed HTML: return whatever was collected
        pass
    extractor._flush()

    sections: list[dict] = []
    current: dict | None = None
    for is_heading, text in extractor.blocks:
        if is_heading:
            current = {"heading": text, "text": ""}
            sections.append(current)
        else:
            if current is None:
                current = {"heading": "Body", "text": ""}
                sections.append(current)
            current["text"] = f"{current['text']}\n\n{text}".strip()
    # Drop heading-only shells (e.g. the paper title heading, empty navs).
    return [s for s in sections if s["text"].strip()]


# --------------------------------------------------------------------------
# Local files: plain text / Markdown
# --------------------------------------------------------------------------

_KNOWN_HEADINGS = {
    "abstract", "introduction", "background", "related work", "method",
    "methods", "methodology", "approach", "algorithm", "experiments",
    "experimental results", "results", "evaluation", "discussion",
    "conclusion", "conclusions", "future work", "acknowledgements",
    "acknowledgments", "references", "appendix",
}


def _heading_of(line: str, markdown: bool) -> str | None:
    """Return the heading text if *line* is a section heading, else None."""
    stripped = line.strip()
    if not stripped or len(stripped) > 120:
        return None
    if markdown:
        match = re.match(r"#{1,6}\s+(.*\S)\s*#*$", stripped)
        if match:
            return match.group(1).strip()
    # Numbered heading: "1 Introduction", "2.1 Related Work"
    match = re.match(r"\d+(?:\.\d+)*\.?\s+([A-Z][A-Za-z][^.!?]{1,80})$", stripped)
    if match and not stripped.endswith((".", ",", ";", ":")):
        return stripped
    # Known unnumbered heading, alone on its line.
    if stripped.rstrip(":").lower() in _KNOWN_HEADINGS:
        return stripped.rstrip(":")
    # ALL-CAPS heading line.
    letters = [c for c in stripped if c.isalpha()]
    if len(letters) >= 3 and all(c.isupper() for c in letters) and len(stripped.split()) <= 8:
        return stripped.title() if stripped.isupper() else stripped
    return None


def _split_sections(lines: list[str], markdown: bool) -> list[dict]:
    sections: list[dict] = []
    current: dict | None = None
    for line in lines:
        heading = _heading_of(line, markdown)
        if heading is not None:
            current = {"heading": heading, "text": ""}
            sections.append(current)
        else:
            if current is None:
                current = {"heading": "Body", "text": ""}
                sections.append(current)
            current["text"] += line + "\n"
    for section in sections:
        section["text"] = section["text"].strip()
    return [s for s in sections if s["text"] or s["heading"].lower() == "abstract"]


def _extract_authors_year(lines: list[str]) -> tuple[list[str], int | None]:
    """Pull explicit ``Authors:`` / ``Year:`` style metadata from the head."""
    authors: list[str] = []
    year: int | None = None
    for line in lines[:40]:
        stripped = line.strip().strip("*_")
        author_match = re.match(r"(?:authors?|by)\s*:\s*(.+)$", stripped, re.IGNORECASE)
        if author_match and not authors:
            authors = _split_authors(author_match.group(1))
        year_match = re.match(
            r"(?:year|published|date)\s*:\s*.*?((?:19|20)\d{2})", stripped, re.IGNORECASE
        )
        if year_match and year is None:
            year = int(year_match.group(1))
        if year is None:
            copyright_match = re.search(r"(?:©|\(c\)|copyright)\s*((?:19|20)\d{2})", stripped, re.I)
            if copyright_match:
                year = int(copyright_match.group(1))
    return authors, year


def _split_authors(text: str) -> list[str]:
    parts = re.split(r"\s*(?:,|;|\band\b|&)\s*", text.strip())
    return [p.strip(" .") for p in parts if p.strip(" .")]


def _abstract_from_sections(sections: list[dict]) -> str:
    for section in sections:
        if section["heading"].strip().lower() == "abstract":
            return section["text"].strip()
    return ""


def _parse_plain(raw: str, source_ref: str, markdown: bool) -> dict:
    lines = raw.splitlines()

    # Title: first Markdown H1, else the first non-empty line if it is
    # plausibly a title (short, not a sentence).
    title = ""
    title_line_index = -1
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if markdown:
            match = re.match(r"#\s+(.*\S)\s*$", stripped)
            if match:
                title = match.group(1).strip()
                title_line_index = index
                break
            # First content is not an H1; fall through to plain heuristic.
        if len(stripped) <= 200 and not stripped.endswith((".", "!", "?")):
            title = stripped.strip("#").strip()
            title_line_index = index
        break

    authors, year = _extract_authors_year(lines)

    body_lines = [line for i, line in enumerate(lines) if i != title_line_index]
    # Drop explicit metadata lines from the body so they are not mistaken
    # for prose (they are preserved in the authors/year fields).
    body_lines = [
        line
        for line in body_lines
        if not re.match(r"\s*(?:authors?|year|published|date)\s*:", line, re.IGNORECASE)
    ]
    sections = _split_sections(body_lines, markdown)
    abstract = _abstract_from_sections(sections)
    if not abstract:
        # Inline "Abstract: ..." paragraph.
        match = re.search(r"(?im)^abstract\s*:\s*(.+)$", raw)
        if match:
            abstract = match.group(1).strip()

    return {
        "title": title,
        "authors": authors,
        "abstract": abstract,
        "year": year,
        "source_type": "file",
        "source_ref": source_ref,
        "url": None,
        "sections": sections,
        "full_text": _join_sections(title, sections),
    }


# --------------------------------------------------------------------------
# Local files: LaTeX
# --------------------------------------------------------------------------


def _braced(text: str, start: int) -> tuple[str, int]:
    """Read a ``{...}`` group starting at *start* (index of ``{``)."""
    depth = 0
    for index in range(start, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1 : index], index + 1
    return text[start + 1 :], len(text)


def _tex_command_arg(tex: str, command: str) -> str:
    match = re.search(r"\\" + command + r"\*?\s*(?:\[[^\]]*\])?\s*\{", tex)
    if not match:
        return ""
    content, _ = _braced(tex, match.end() - 1)
    return content


def _strip_tex(tex: str) -> str:
    """Reasonably strip LaTeX markup, keeping the prose."""
    # Comments (unescaped % to end of line).
    tex = re.sub(r"(?<!\\)%.*", "", tex)
    # Drop preamble-ish / non-prose commands with their arguments.
    tex = re.sub(
        r"\\(?:documentclass|usepackage|bibliography|bibliographystyle|"
        r"includegraphics|label|ref|eqref|cite|citep|citet|input|include|"
        r"thanks|affiliation|email|address|maketitle|tableofcontents)"
        r"\*?\s*(?:\[[^\]]*\])?\s*(?:\{[^{}]*\})?",
        " ",
        tex,
    )
    # Environments keep their contents; list items become bullets.
    tex = re.sub(r"\\(?:begin|end)\s*\{[^{}]*\}(?:\[[^\]]*\])?", "\n", tex)
    tex = re.sub(r"\\item\b\s*(?:\[[^\]]*\])?", "\n- ", tex)
    # Math delimiters: keep the inner symbols as plain text.
    tex = tex.replace("$$", " ").replace("$", " ")
    # Text commands keep their argument: \textbf{...} -> ...
    for _ in range(6):  # nested commands
        new = re.sub(r"\\[a-zA-Z@]+\*?\s*(?:\[[^\]]*\])?\s*\{([^{}]*)\}", r"\1", tex)
        if new == tex:
            break
        tex = new
    # Remaining bare commands and escapes.
    tex = re.sub(r"\\[a-zA-Z@]+\*?", " ", tex)
    tex = (
        tex.replace("\\&", "&").replace("\\%", "%").replace("\\_", "_")
        .replace("\\#", "#").replace("~", " ").replace("{", "").replace("}", "")
        .replace("``", '"').replace("''", '"').replace("--", "-")
    )
    tex = re.sub(r"[ \t]+", " ", tex)
    tex = re.sub(r"\n{3,}", "\n\n", tex)
    return tex.strip()


def _parse_tex(raw: str, source_ref: str) -> dict:
    title = " ".join(_strip_tex(_tex_command_arg(raw, "title")).split())
    author_raw = _tex_command_arg(raw, "author")
    authors: list[str] = []
    if author_raw:
        for chunk in re.split(r"\\and\b", author_raw):
            cleaned = " ".join(_strip_tex(chunk).split())
            authors.extend(_split_authors(cleaned))
    year = None
    date_text = _strip_tex(_tex_command_arg(raw, "date"))
    year_match = re.search(r"((?:19|20)\d{2})", date_text)
    if year_match:
        year = int(year_match.group(1))

    abstract = ""
    abstract_match = re.search(
        r"\\begin\{abstract\}(.*?)\\end\{abstract\}", raw, re.DOTALL
    )
    if abstract_match:
        abstract = _strip_tex(abstract_match.group(1))

    # Body: after \begin{document} when present, minus the abstract env.
    body = raw
    doc_match = re.search(r"\\begin\{document\}", body)
    if doc_match:
        body = body[doc_match.end() :]
    body = re.sub(r"\\end\{document\}.*", "", body, flags=re.DOTALL)
    if abstract_match:
        body = re.sub(
            r"\\begin\{abstract\}.*?\\end\{abstract\}", "", body, flags=re.DOTALL
        )
    # Title/author/date commands are metadata, not body prose.
    body = re.sub(
        r"\\(?:title|author|date)\*?\s*(?:\[[^\]]*\])?\s*\{[^{}]*\}", "", body
    )

    # Split on \section / \subsection, stripping each chunk.
    parts = re.split(r"\\(?:sub)*section\*?\s*(?:\[[^\]]*\])?\s*\{", body)
    sections: list[dict] = []
    if abstract:
        sections.append({"heading": "Abstract", "text": abstract})
    if parts and _strip_tex(parts[0]):
        sections.append({"heading": "Body", "text": _strip_tex(parts[0])})
    for part in parts[1:]:
        # part starts with "Heading} rest of section..."
        heading_raw, _, rest = part.partition("}")
        heading = " ".join(_strip_tex(heading_raw).split()) or "Section"
        text = _strip_tex(rest)
        if text:
            sections.append({"heading": heading, "text": text})

    return {
        "title": title,
        "authors": authors,
        "abstract": abstract,
        "year": year,
        "source_type": "file",
        "source_ref": source_ref,
        "url": None,
        "sections": sections,
        "full_text": _join_sections(title, sections),
    }


def _join_sections(title: str, sections: list[dict]) -> str:
    chunks = []
    if title:
        chunks.append(title)
    for section in sections:
        chunks.append(f"{section['heading']}\n{section['text']}".strip())
    return "\n\n".join(chunk for chunk in chunks if chunk).strip()

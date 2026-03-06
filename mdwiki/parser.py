from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml
from markdown_it import MarkdownIt
from markdown_it.token import Token

from .models import Heading, Page
from .normalize import strip_parens_suffix
from .slug import output_html_filename, stable_slug_from_relpath


@dataclass(frozen=True)
class ParsedMarkdown:
    front_matter: dict[str, Any]
    body: str


def split_front_matter(raw: str) -> ParsedMarkdown:
    if raw.startswith("---\n") or raw.startswith("---\r\n"):
        # Find the closing '---' line.
        lines = raw.splitlines(keepends=True)
        if len(lines) >= 3:
            end_idx = None
            for i in range(1, len(lines)):
                if lines[i].strip() == "---":
                    end_idx = i
                    break
            if end_idx is not None:
                fm_text = "".join(lines[1:end_idx])
                body = "".join(lines[end_idx + 1 :])
                fm = yaml.safe_load(fm_text) or {}
                if not isinstance(fm, dict):
                    fm = {}
                return ParsedMarkdown(front_matter=fm, body=body)
    return ParsedMarkdown(front_matter={}, body=raw)


def _first_h1_title(tokens: list[Token]) -> str | None:
    for i, tok in enumerate(tokens):
        if tok.type == "heading_open" and tok.tag == "h1":
            if i + 1 < len(tokens) and tokens[i + 1].type == "inline":
                title = (tokens[i + 1].content or "").strip()
                return title or None
    return None


def _extract_headings(tokens: list[Token]) -> list[Heading]:
    headings: list[Heading] = []
    # Anchors are added later during render (need per-page de-dupe),
    # but we still keep raw heading texts here for indexing if needed.
    for i, tok in enumerate(tokens):
        if tok.type == "heading_open" and tok.tag and tok.tag.startswith("h"):
            try:
                level = int(tok.tag[1:])
            except ValueError:
                continue
            if i + 1 < len(tokens) and tokens[i + 1].type == "inline":
                text = (tokens[i + 1].content or "").strip()
                if not text:
                    continue
                headings.append(Heading(level=level, text=text, anchor=""))
    return headings


def parse_page(source_path: Path, *, source_dir: Path, output_dir: Path) -> Page:
    raw = source_path.read_text(encoding="utf-8")
    parsed = split_front_matter(raw)

    md = MarkdownIt("commonmark", {"html": True})
    md.enable("table")
    tokens = md.parse(parsed.body)

    fm = parsed.front_matter
    title = None
    title_source: Literal["front_matter", "h1", "filename"] = "filename"
    if isinstance(fm.get("title"), str) and fm["title"].strip():
        title = fm["title"].strip()
        title_source = "front_matter"
    if title is None:
        title = _first_h1_title(tokens)
        if title is not None:
            title_source = "h1"
    if title is None:
        title = source_path.stem
        title_source = "filename"

    rel = source_path.relative_to(source_dir)
    slug = stable_slug_from_relpath(rel)
    output_path = output_dir / output_html_filename(slug)

    aliases: list[str] = []
    fm_aliases = fm.get("aliases")
    if isinstance(fm_aliases, list):
        for a in fm_aliases:
            if isinstance(a, str) and a.strip():
                aliases.append(a.strip())
    aliases.append(source_path.stem)
    aliases.append(title)
    stripped = strip_parens_suffix(title)
    if stripped and stripped != title:
        aliases.append(stripped)

    # de-dupe while preserving order
    seen: set[str] = set()
    deduped_aliases: list[str] = []
    for a in aliases:
        if a in seen:
            continue
        seen.add(a)
        deduped_aliases.append(a)

    page = Page(
        source_path=source_path,
        source_rel=rel,
        output_path=output_path,
        canonical_title=title,
        title_source=title_source,
        slug=slug,
        aliases=deduped_aliases,
        raw_markdown=raw,
        headings=_extract_headings(tokens),
        infobox={},
    )
    return page

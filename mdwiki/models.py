from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


@dataclass(frozen=True)
class Heading:
    level: int
    text: str
    anchor: str


@dataclass(frozen=True)
class Link:
    source_slug: str
    target_slug: str
    text: str
    kind: Literal["explicit", "wikilink", "auto"]


@dataclass(frozen=True)
class BrokenLink:
    source_slug: str
    href: str
    text: str
    reason: str


@dataclass(frozen=True)
class Mention:
    source_slug: str
    text: str
    context: str
    candidates: tuple[str, ...] = ()
    reason: Literal["ambiguous", "missing"] = "missing"


@dataclass
class Page:
    source_path: Path
    source_rel: Path
    output_path: Path
    canonical_title: str
    title_source: Literal["front_matter", "h1", "filename"]
    slug: str
    aliases: list[str] = field(default_factory=list)
    summary: str | None = None
    category: str | None = None
    headings: list[Heading] = field(default_factory=list)
    raw_markdown: str = ""
    html_content: str = ""
    infobox: dict[str, object] = field(default_factory=dict)

    outgoing_links: list[Link] = field(default_factory=list)
    incoming_links: list[Link] = field(default_factory=list)
    broken_links: list[BrokenLink] = field(default_factory=list)
    ambiguous_links: list[Mention] = field(default_factory=list)
    unresolved_mentions: list[Mention] = field(default_factory=list)

    explicit_link_count: int = 0
    rewritten_link_count: int = 0
    auto_link_count: int = 0

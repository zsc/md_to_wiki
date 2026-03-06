from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable
from urllib.parse import unquote

from jinja2 import Environment, PackageLoader, select_autoescape
from markdown_it import MarkdownIt
from markdown_it.token import Token
from markupsafe import Markup, escape

from .config import SiteConfig
from .i18n import ui_labels
from .indexer import SiteIndex
from .models import BrokenLink, Heading, Link, Mention, Page
from .normalize import is_latinish, is_word_char, normalize_key, normalize_preserve_len
from .slug import disambiguation_slug
from .trie import AliasTrie
from .wikilinks import wikilinks_plugin

_URL_RE = re.compile(r"(https?://|www\.)\S+", re.IGNORECASE)


@dataclass
class RenderResult:
    html: str
    headings: list[Heading]
    outgoing_links: list[Link]
    broken_links: list[BrokenLink]
    ambiguous_links: list[Mention]
    unresolved_mentions: list[Mention]
    explicit_link_count: int
    rewritten_link_count: int
    auto_link_count: int


def _build_markdown() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": True})
    md.enable("table")
    wikilinks_plugin(md)
    return md


def _heading_anchor_slug(text: str) -> str:
    s = normalize_preserve_len(text).strip()
    out: list[str] = []
    prev_dash = False
    for ch in s:
        if ch.isalnum() or ("\u4e00" <= ch <= "\u9fff"):
            out.append(ch)
            prev_dash = False
            continue
        if ch in ("-", "_"):
            out.append("-")
            prev_dash = True
            continue
        if ch.isspace() or ch in ("/", "\\", ".", ",", ":", ";", "!", "?", "(", ")", "[", "]", "{", "}"):
            if not prev_dash and out:
                out.append("-")
                prev_dash = True
            continue
    anchor = "".join(out).strip("-")
    return anchor


def _collect_heading_text(inline: Token) -> str:
    return (inline.content or "").strip()


def _token_attr_get(token: Token, name: str) -> str | None:
    return token.attrGet(name)


def _token_attr_set(token: Token, name: str, value: str) -> None:
    token.attrSet(name, value)


def _token_attr_add_class(token: Token, class_name: str) -> None:
    existing = token.attrGet("class")
    if not existing:
        token.attrSet("class", class_name)
        return
    classes = set(str(existing).split())
    if class_name in classes:
        return
    token.attrJoin("class", class_name)


def _build_toc_html(headings: list[Heading], *, title: str = "Contents") -> str:
    items = [h for h in headings if 2 <= h.level <= 4 and h.anchor]
    if not items:
        return ""

    html: list[str] = [f'<div class="toc"><div class="toc-title">{_escape_html(title)}</div>']
    level_stack: list[int] = []
    current_level = 0

    def open_level(level: int) -> None:
        nonlocal current_level
        html.append("<ul>")
        level_stack.append(level)
        current_level = level

    def close_level() -> None:
        nonlocal current_level
        html.append("</ul>")
        level_stack.pop()
        current_level = level_stack[-1] if level_stack else 0

    for h in items:
        if current_level == 0:
            open_level(h.level)
        while current_level and h.level > current_level:
            open_level(h.level)
        while current_level and h.level < current_level:
            close_level()
        html.append(f'<li><a href="#{h.anchor}">{_escape_html(h.text)}</a></li>')

    while level_stack:
        close_level()

    html.append("</div>")
    return "".join(html)


def _escape_html(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


def _find_url_spans(text: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in _URL_RE.finditer(text)]


def _in_spans(pos: int, spans: list[tuple[int, int]]) -> bool:
    for a, b in spans:
        if a <= pos < b:
            return True
    return False


def _latin_boundary_ok(raw: str, start: int, end: int) -> bool:
    before = raw[start - 1] if start > 0 else ""
    after = raw[end] if end < len(raw) else ""
    if before and is_word_char(before.lower()):
        return False
    if after and is_word_char(after.lower()):
        return False
    return True


def _choose_target_slug(
    *,
    candidates: list[str],
    mention_text: str,
    index: SiteIndex,
) -> str | None:
    if len(candidates) == 1:
        return candidates[0]
    mention_key = normalize_key(mention_text)
    exact_title = [s for s in candidates if normalize_key(index.pages_by_slug[s].canonical_title) == mention_key]
    if len(exact_title) == 1:
        return exact_title[0]
    return None


def _autolink_text(
    *,
    page: Page,
    raw_text: str,
    alias_trie: AliasTrie,
    index: SiteIndex,
    max_links: int,
    paragraph_linked_targets: set[str],
    auto_links_used: int,
) -> tuple[list[Token], int, list[Link], list[Mention]]:
    """
    Transform a raw text chunk into a list of inline tokens with auto-links inserted.
    """
    if not raw_text or auto_links_used >= max_links:
        t = Token("text", "", 0)
        t.content = raw_text
        return [t], auto_links_used, [], []

    norm = normalize_preserve_len(raw_text)
    url_spans = _find_url_spans(raw_text)

    out: list[Token] = []
    i = 0
    outgoing: list[Link] = []
    mentions: list[Mention] = []

    while i < len(raw_text):
        if auto_links_used >= max_links:
            t = Token("text", "", 0)
            t.content = raw_text[i:]
            out.append(t)
            break

        if _in_spans(i, url_spans):
            # Copy through the whole URL span as plain text.
            span = next((s for s in url_spans if s[0] <= i < s[1]), None)
            if span is None:
                # Shouldn't happen; fail safe.
                t = Token("text", "", 0)
                t.content = raw_text[i:]
                out.append(t)
                break
            a, b = span
            if a > i:
                t = Token("text", "", 0)
                t.content = raw_text[i:a]
                out.append(t)
            t = Token("text", "", 0)
            t.content = raw_text[a:b]
            out.append(t)
            i = b
            continue

        match = alias_trie.longest_match_at(norm, i)
        if not match:
            # emit one char to avoid O(n^2) on long unmatched stretches
            t = Token("text", "", 0)
            t.content = raw_text[i]
            out.append(t)
            i += 1
            continue

        start = i
        end = i + len(match)
        mention = raw_text[start:end]

        # Basic safety: avoid very short aliases
        if len(mention.strip()) < 2:
            t = Token("text", "", 0)
            t.content = raw_text[i]
            out.append(t)
            i += 1
            continue

        if is_latinish(mention) and not _latin_boundary_ok(raw_text, start, end):
            t = Token("text", "", 0)
            t.content = raw_text[i]
            out.append(t)
            i += 1
            continue

        candidates = index.alias_scan_to_slugs.get(match, [])
        target_slug = _choose_target_slug(candidates=candidates, mention_text=mention, index=index)
        if target_slug is None:
            ctx = raw_text[max(0, start - 25) : min(len(raw_text), end + 25)]
            reason = "ambiguous" if len(candidates) > 1 else "missing"
            mentions.append(
                Mention(
                    source_slug=page.slug,
                    text=mention,
                    context=ctx,
                    candidates=tuple(candidates),
                    reason=reason,
                )
            )
            # emit one char and continue (conservative)
            t = Token("text", "", 0)
            t.content = raw_text[i]
            out.append(t)
            i += 1
            continue

        if target_slug == page.slug:
            # Don't self-link.
            t = Token("text", "", 0)
            t.content = raw_text[i]
            out.append(t)
            i += 1
            continue

        if target_slug in paragraph_linked_targets:
            # Only link the first mention of a page per paragraph.
            t = Token("text", "", 0)
            t.content = raw_text[i]
            out.append(t)
            i += 1
            continue

        # Emit preceding text
        if start > i:
            t = Token("text", "", 0)
            t.content = raw_text[i:start]
            out.append(t)

        link_open = Token("link_open", "a", 1)
        link_open.attrSet("href", f"{target_slug}.html")
        out.append(link_open)

        t = Token("text", "", 0)
        t.content = mention
        out.append(t)

        out.append(Token("link_close", "a", -1))

        outgoing.append(Link(source_slug=page.slug, target_slug=target_slug, text=mention, kind="auto"))
        paragraph_linked_targets.add(target_slug)
        auto_links_used += 1
        i = end

    return out, auto_links_used, outgoing, mentions


def render_markdown_page(
    page: Page,
    *,
    body_markdown: str,
    index: SiteIndex,
    config: SiteConfig,
    alias_trie: AliasTrie,
    asset_resolver: Callable[[Page, str], str | None] | None = None,
) -> RenderResult:
    md = _build_markdown()
    tokens = md.parse(body_markdown)

    headings: list[Heading] = []
    outgoing: list[Link] = []
    broken: list[BrokenLink] = []
    ambiguous_links: list[Mention] = []
    unresolved: list[Mention] = []

    heading_counts: dict[str, int] = {}
    for i, tok in enumerate(tokens):
        if tok.type == "heading_open" and tok.tag and tok.tag.startswith("h"):
            if i + 1 < len(tokens) and tokens[i + 1].type == "inline":
                text = _collect_heading_text(tokens[i + 1])
                base = _heading_anchor_slug(text) or "h"
                n = heading_counts.get(base, 0)
                heading_counts[base] = n + 1
                anchor = base if n == 0 else f"{base}-{n+1}"
                _token_attr_set(tok, "id", anchor)
                try:
                    level = int(tok.tag[1:])
                except ValueError:
                    level = 0
                if level:
                    headings.append(Heading(level=level, text=text, anchor=anchor))

    explicit_link_count = 0
    rewritten_link_count = 0
    auto_link_count = 0

    # Walk tokens, rewrite explicit links and add auto-links inside paragraphs.
    for idx, tok in enumerate(tokens):
        if tok.type != "inline" or not tok.children:
            continue

        prev_type = tokens[idx - 1].type if idx - 1 >= 0 else ""
        in_heading = prev_type == "heading_open"

        new_children: list[Token] = []
        inside_link = False
        paragraph_linked_targets: set[str] = set()
        links_used = 0

        for child in tok.children:
            if child.type == "link_open":
                inside_link = True
                explicit_link_count += 1
                href = _token_attr_get(child, "href") or ""
                text_preview = ""
                if href:
                    rewritten = _rewrite_link_href(
                        page=page,
                        href=href,
                        child=child,
                        index=index,
                        broken=broken,
                        ambiguous_links=ambiguous_links,
                        outgoing=outgoing,
                    )
                    if rewritten:
                        rewritten_link_count += 1
                new_children.append(child)
                continue

            if child.type == "link_close":
                inside_link = False
                new_children.append(child)
                continue

            if child.type == "image":
                if asset_resolver is not None:
                    src = child.attrGet("src") or ""
                    if isinstance(src, str) and src:
                        new_src = asset_resolver(page, src)
                        if new_src:
                            child.attrSet("src", new_src)
                new_children.append(child)
                continue

            if (
                not in_heading
                and config.auto_link_plain_mentions
                and not inside_link
                and child.type == "text"
            ):
                max_links = max(0, int(config.max_auto_links_per_paragraph))
                replaced, links_used, new_out, new_unres = _autolink_text(
                    page=page,
                    raw_text=child.content or "",
                    alias_trie=alias_trie,
                    index=index,
                    max_links=max_links,
                    paragraph_linked_targets=paragraph_linked_targets,
                    auto_links_used=links_used,
                )
                if new_out:
                    auto_link_count += len(new_out)
                    outgoing.extend(new_out)
                if new_unres:
                    unresolved.extend(new_unres)
                new_children.extend(replaced)
                continue

            new_children.append(child)

        tok.children = new_children

    html = md.renderer.render(tokens, md.options, {})
    return RenderResult(
        html=html,
        headings=headings,
        outgoing_links=outgoing,
        broken_links=broken,
        ambiguous_links=ambiguous_links,
        unresolved_mentions=unresolved,
        explicit_link_count=explicit_link_count,
        rewritten_link_count=rewritten_link_count,
        auto_link_count=auto_link_count,
    )


def _rewrite_link_href(
    *,
    page: Page,
    href: str,
    child: Token,
    index: SiteIndex,
    broken: list[BrokenLink],
    ambiguous_links: list[Mention],
    outgoing: list[Link],
) -> bool:
    # Keep purely in-page anchors.
    if href.startswith("#"):
        return False

    # Treat wikilinks (href is a page name / alias).
    if _token_attr_get(child, "data-mdwiki") == "wikilink":
        target = href.strip()
        alias_key = normalize_key(target)
        candidates = index.alias_to_slugs.get(alias_key, [])
        chosen = _choose_target_slug(candidates=candidates, mention_text=target, index=index)
        if chosen is None:
            if len(candidates) > 1:
                # Rewrite to a derived disambiguation page.
                disambig = disambiguation_slug(alias_key)
                _token_attr_set(child, "href", f"{disambig}.html")
                _token_attr_add_class(child, "disambig-link")
                ambiguous_links.append(
                    Mention(
                        source_slug=page.slug,
                        text=target,
                        context=target,
                        candidates=tuple(candidates),
                        reason="ambiguous",
                    )
                )
                return True

            _token_attr_add_class(child, "broken-link")
            _token_attr_set(child, "href", "#")
            broken.append(BrokenLink(source_slug=page.slug, href=href, text=target, reason="missing"))
            return False
        _token_attr_set(child, "href", f"{chosen}.html")
        outgoing.append(Link(source_slug=page.slug, target_slug=chosen, text=target, kind="wikilink"))
        return True

    # Skip absolute URLs and mailto.
    lower = href.lower()
    if "://" in lower or lower.startswith("mailto:"):
        return False

    # Resolve local markdown path.
    # Support anchors: ./Foo.md#section
    path_part, frag = (href.split("#", 1) + [""])[:2]
    path_part = unquote(path_part)

    if not path_part.lower().endswith(".md"):
        return False

    source_dir = page.source_path.parent
    target_path = (source_dir / path_part).resolve()
    target_page = index.pages_by_source.get(target_path)
    if not target_page:
        _token_attr_add_class(child, "broken-link")
        _token_attr_set(child, "href", "#")
        broken.append(BrokenLink(source_slug=page.slug, href=href, text=href, reason="missing"))
        return False

    new_href = f"{target_page.slug}.html"
    if frag:
        new_href += f"#{frag}"
    _token_attr_set(child, "href", new_href)
    outgoing.append(Link(source_slug=page.slug, target_slug=target_page.slug, text=href, kind="explicit"))
    return True


def build_page_html(
    page: Page,
    *,
    config: SiteConfig,
    toc_html: str,
    site_pages: list[Page],
    index: SiteIndex,
) -> str:
    env = Environment(
        loader=PackageLoader("mdwiki", "templates"),
        autoescape=select_autoescape(["html", "xml"]),
    )
    def linkify_infobox_value(value: str) -> Markup:
        if not isinstance(value, str) or not value.strip():
            return escape(value)
        candidates = index.alias_to_slugs.get(normalize_key(value), [])
        chosen = _choose_target_slug(candidates=candidates, mention_text=value, index=index)
        if not chosen or chosen == page.slug:
            return escape(value)
        return Markup(f'<a href="{chosen}.html">{escape(value)}</a>')

    env.filters["linkify"] = linkify_infobox_value
    tmpl = env.get_template("page.html")

    title_by_slug = {p.slug: p.canonical_title for p in site_pages}
    incoming_sources = sorted(
        {l.source_slug for l in page.incoming_links if l.source_slug in title_by_slug},
        key=lambda s: title_by_slug.get(s, s).casefold(),
    )
    outgoing_targets = sorted(
        {l.target_slug for l in page.outgoing_links if l.target_slug in title_by_slug and l.target_slug != page.slug},
        key=lambda s: title_by_slug.get(s, s).casefold(),
    )

    return tmpl.render(
        site_name=config.site_name,
        site_lang=config.site_lang,
        labels=ui_labels(config.site_lang),
        page=page,
        toc_html=toc_html,
        site_pages=site_pages,
        title_by_slug=title_by_slug,
        incoming_sources=incoming_sources,
        outgoing_targets=outgoing_targets,
        base_url=config.base_url,
    )

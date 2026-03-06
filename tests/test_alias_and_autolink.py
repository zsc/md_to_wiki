from __future__ import annotations

from pathlib import Path

from mdwiki.config import SiteConfig
from mdwiki.indexer import build_site_index
from mdwiki.parser import parse_page, split_front_matter
from mdwiki.renderer import render_markdown_page
from mdwiki.trie import AliasTrie


def test_autolink_cjk_and_english_aliases(tmp_path: Path) -> None:
    src = tmp_path / "content"
    out = tmp_path / "html"
    src.mkdir()

    loop = src / "Event Loop.md"
    loop.write_text(
        "---\n"
        "title: 事件循环\n"
        "aliases:\n"
        "  - Event Loop\n"
        "  - event loop\n"
        "---\n"
        "# 事件循环\n",
        encoding="utf-8",
    )
    model = src / "异步模型.md"
    model.write_text("# 异步模型\n\n这种异步模型常常依赖事件循环。\nAlso: event loop.\n", encoding="utf-8")

    p_loop = parse_page(loop, source_dir=src, output_dir=out)
    p_model = parse_page(model, source_dir=src, output_dir=out)
    index = build_site_index([p_loop, p_model])

    trie = AliasTrie()
    for k in index.alias_scan_to_slugs.keys():
        trie.add(k)

    pm = split_front_matter(model.read_text(encoding="utf-8"))
    res = render_markdown_page(
        p_model,
        body_markdown=pm.body,
        index=index,
        config=SiteConfig(auto_link_plain_mentions=True, max_auto_links_per_paragraph=10),
        alias_trie=trie,
    )
    assert f'href="{p_loop.slug}.html"' in res.html


def test_autolink_skips_code_and_urls(tmp_path: Path) -> None:
    src = tmp_path / "content"
    out = tmp_path / "html"
    src.mkdir()

    loop = src / "Event Loop.md"
    loop.write_text("# Event Loop\n", encoding="utf-8")
    a = src / "A.md"
    a.write_text(
        "Code: `Event Loop`\n\n"
        "URL: https://example.com/Event-Loop\n\n"
        "Text: Event Loop\n",
        encoding="utf-8",
    )

    p_loop = parse_page(loop, source_dir=src, output_dir=out)
    p_a = parse_page(a, source_dir=src, output_dir=out)
    index = build_site_index([p_loop, p_a])

    trie = AliasTrie()
    for k in index.alias_scan_to_slugs.keys():
        trie.add(k)

    pm = split_front_matter(a.read_text(encoding="utf-8"))
    res = render_markdown_page(
        p_a,
        body_markdown=pm.body,
        index=index,
        config=SiteConfig(auto_link_plain_mentions=True, max_auto_links_per_paragraph=10),
        alias_trie=trie,
    )
    # Only the final plain text mention should be linked.
    assert res.html.count(f'href="{p_loop.slug}.html"') == 1


def test_ambiguous_mention_is_reported_not_linked(tmp_path: Path) -> None:
    src = tmp_path / "content"
    out = tmp_path / "html"
    src.mkdir()

    a1 = src / "Apple1.md"
    a2 = src / "Apple2.md"
    ref = src / "Ref.md"
    a1.write_text("---\naliases: [Apple]\n---\n# Apple 1\n", encoding="utf-8")
    a2.write_text("---\naliases: [Apple]\n---\n# Apple 2\n", encoding="utf-8")
    ref.write_text("Apple is mentioned.\n", encoding="utf-8")

    p1 = parse_page(a1, source_dir=src, output_dir=out)
    p2 = parse_page(a2, source_dir=src, output_dir=out)
    pref = parse_page(ref, source_dir=src, output_dir=out)
    index = build_site_index([p1, p2, pref])

    trie = AliasTrie()
    for k in index.alias_scan_to_slugs.keys():
        trie.add(k)

    pm = split_front_matter(ref.read_text(encoding="utf-8"))
    res = render_markdown_page(
        pref,
        body_markdown=pm.body,
        index=index,
        config=SiteConfig(auto_link_plain_mentions=True, max_auto_links_per_paragraph=10),
        alias_trie=trie,
    )
    assert "href=" not in res.html  # no auto link
    assert any(m.reason == "ambiguous" for m in res.unresolved_mentions)


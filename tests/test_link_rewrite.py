from __future__ import annotations

from pathlib import Path

from mdwiki.config import SiteConfig
from mdwiki.indexer import build_site_index
from mdwiki.models import Page
from mdwiki.parser import parse_page, split_front_matter
from mdwiki.renderer import render_markdown_page
from mdwiki.trie import AliasTrie


def _render(page: Page, *, index, alias_trie) -> str:
    raw = page.source_path.read_text(encoding="utf-8")
    pm = split_front_matter(raw)
    res = render_markdown_page(
        page,
        body_markdown=pm.body,
        index=index,
        config=SiteConfig(auto_link_plain_mentions=False),
        alias_trie=alias_trie,
    )
    return res.html


def test_explicit_markdown_link_rewrite(tmp_path: Path) -> None:
    src = tmp_path / "content"
    out = tmp_path / "html"
    src.mkdir()

    a = src / "A.md"
    b = src / "B.md"
    b.write_text("# B\n", encoding="utf-8")
    a.write_text("[go](./B.md)\n", encoding="utf-8")

    pa = parse_page(a, source_dir=src, output_dir=out)
    pb = parse_page(b, source_dir=src, output_dir=out)
    index = build_site_index([pa, pb])
    trie = AliasTrie()

    html = _render(pa, index=index, alias_trie=trie)
    assert f'href="{pb.slug}.html"' in html


def test_link_with_anchor_preserved(tmp_path: Path) -> None:
    src = tmp_path / "content"
    out = tmp_path / "html"
    src.mkdir()

    a = src / "A.md"
    b = src / "B.md"
    b.write_text("# B\n\n## Section\n", encoding="utf-8")
    a.write_text("[go](./B.md#Section)\n", encoding="utf-8")

    pa = parse_page(a, source_dir=src, output_dir=out)
    pb = parse_page(b, source_dir=src, output_dir=out)
    index = build_site_index([pa, pb])
    trie = AliasTrie()

    html = _render(pa, index=index, alias_trie=trie)
    assert f'href="{pb.slug}.html#Section"' in html


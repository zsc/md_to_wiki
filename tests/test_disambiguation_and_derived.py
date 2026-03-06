from __future__ import annotations

from pathlib import Path

from mdwiki.build import build_site
from mdwiki.config import SiteConfig
from mdwiki.indexer import build_site_index
from mdwiki.normalize import normalize_key
from mdwiki.parser import parse_page, split_front_matter
from mdwiki.renderer import render_markdown_page
from mdwiki.slug import disambiguation_slug
from mdwiki.trie import AliasTrie


def test_ambiguous_wikilink_rewrites_to_disambiguation(tmp_path: Path) -> None:
    src = tmp_path / "content"
    out = tmp_path / "html"
    src.mkdir()

    p1 = src / "Apple1.md"
    p2 = src / "Apple2.md"
    ref = src / "Ref.md"
    p1.write_text("---\ntitle: Apple 1\naliases: [Apple]\n---\n\nApple 1.\n", encoding="utf-8")
    p2.write_text("---\ntitle: Apple 2\naliases: [Apple]\n---\n\nApple 2.\n", encoding="utf-8")
    ref.write_text("See [[Apple]].\n", encoding="utf-8")

    page1 = parse_page(p1, source_dir=src, output_dir=out)
    page2 = parse_page(p2, source_dir=src, output_dir=out)
    ref_page = parse_page(ref, source_dir=src, output_dir=out)
    index = build_site_index([page1, page2, ref_page])

    trie = AliasTrie()
    for k in index.alias_scan_to_slugs.keys():
        trie.add(k)

    pm = split_front_matter(ref.read_text(encoding="utf-8"))
    res = render_markdown_page(
        ref_page,
        body_markdown=pm.body,
        index=index,
        config=SiteConfig(auto_link_plain_mentions=False),
        alias_trie=trie,
    )

    dis_slug = disambiguation_slug(normalize_key("Apple"))
    assert f'href="{dis_slug}.html"' in res.html
    assert "disambig-link" in res.html
    assert len(res.ambiguous_links) == 1


def test_build_emits_derived_pages(tmp_path: Path) -> None:
    src = tmp_path / "content"
    out = tmp_path / "site"
    src.mkdir()

    (src / "A.md").write_text("---\ntitle: Alpha\ntype: 工具\n---\n\nText.\n", encoding="utf-8")
    (src / "B.md").write_text("---\ntitle: Beta\ntype: 概念\n---\n\nText.\n", encoding="utf-8")
    (src / "Apple1.md").write_text("---\ntitle: Apple 1\naliases: [Apple]\n---\n\nText.\n", encoding="utf-8")
    (src / "Apple2.md").write_text("---\ntitle: Apple 2\naliases: [Apple]\n---\n\nText.\n", encoding="utf-8")

    build_site(SiteConfig(site_lang="zh-CN", source_dir=src, output_dir=out))

    assert (out / "topic-index.html").exists()
    assert (out / "table-index.html").exists()
    assert (out / "disambig-index.html").exists()

    dis_slug = disambiguation_slug(normalize_key("Apple"))
    assert (out / f"{dis_slug}.html").exists()


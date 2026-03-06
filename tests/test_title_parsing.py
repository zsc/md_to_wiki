from __future__ import annotations

from pathlib import Path

from mdwiki.parser import parse_page


def test_title_from_front_matter(tmp_path: Path) -> None:
    src = tmp_path / "content"
    out = tmp_path / "html"
    src.mkdir()
    md = src / "A.md"
    md.write_text("---\ntitle: Hello\n---\n# Not Used\n", encoding="utf-8")

    page = parse_page(md, source_dir=src, output_dir=out)
    assert page.canonical_title == "Hello"


def test_title_from_h1(tmp_path: Path) -> None:
    src = tmp_path / "content"
    out = tmp_path / "html"
    src.mkdir()
    md = src / "A.md"
    md.write_text("# Heading Title\n\nBody\n", encoding="utf-8")

    page = parse_page(md, source_dir=src, output_dir=out)
    assert page.canonical_title == "Heading Title"


def test_title_from_filename(tmp_path: Path) -> None:
    src = tmp_path / "content"
    out = tmp_path / "html"
    src.mkdir()
    md = src / "FileName.md"
    md.write_text("No title\n", encoding="utf-8")

    page = parse_page(md, source_dir=src, output_dir=out)
    assert page.canonical_title == "FileName"


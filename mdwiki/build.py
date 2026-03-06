from __future__ import annotations

import json
import hashlib
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from jinja2 import Environment, PackageLoader, select_autoescape
from markupsafe import escape

from .config import SiteConfig
from .discover import discover_markdown_files
from .i18n import ui_labels
from .indexer import SiteIndex, build_site_index
from .models import Link, Page
from .parser import parse_page, split_front_matter
from .renderer import _build_toc_html, build_page_html, render_markdown_page
from .trie import AliasTrie
from .slug import disambiguation_slug, slugify_ascii, stable_slug_from_text


@dataclass(frozen=True)
class BuildStats:
    total_pages: int
    explicit_links: int
    rewritten_links: int
    auto_links: int
    broken_links: int
    ambiguous_mentions: int
    missing_mentions: int


def build_site(config: SiteConfig) -> None:
    src = config.source_dir
    out = config.output_dir
    src = src.resolve()
    out = out.resolve()

    if not src.exists():
        raise FileNotFoundError(f"Source directory not found: {src}")

    _safe_clean_output_dir(out)
    (out / "assets").mkdir(parents=True, exist_ok=True)

    md_files = discover_markdown_files(src, ignore_dirs=config.ignore_dirs, ignore_files=config.ignore_files)
    pages: list[Page] = [parse_page(p, source_dir=src, output_dir=out) for p in md_files]
    index = build_site_index(pages)

    alias_trie = AliasTrie()
    for alias_scan in index.alias_scan_to_slugs.keys():
        alias_trie.add(alias_scan)

    media_map: dict[Path, Path] = {}

    def asset_resolver(page: Page, src_value: str) -> str | None:
        lower = src_value.lower()
        if "://" in lower or lower.startswith("data:"):
            return None
        path_part = src_value.split("#", 1)[0].split("?", 1)[0]
        path_part = unquote(path_part)
        source_asset = (page.source_path.parent / path_part).resolve()
        if not source_asset.exists() or not source_asset.is_file():
            return None

        rel_for_hash = None
        try:
            rel_for_hash = source_asset.relative_to(src)
            rel_key = rel_for_hash.as_posix()
        except ValueError:
            rel_key = str(source_asset)

        digest = hashlib.sha1(rel_key.encode("utf-8")).hexdigest()[:10]
        stem = slugify_ascii(source_asset.stem) or "asset"
        ext = source_asset.suffix.lower()
        filename = f"{stem}-{digest}{ext}"
        dest = out / "assets" / "media" / filename
        media_map[source_asset] = dest
        return f"assets/media/{filename}"

    # First pass: render markdown -> HTML content, collect links/mentions.
    for p in pages:
        raw = p.source_path.read_text(encoding="utf-8")
        pm = split_front_matter(raw)
        p.category = _extract_category(pm.front_matter)
        p.infobox = _extract_infobox(pm.front_matter, config=config)
        result = render_markdown_page(
            p,
            body_markdown=pm.body,
            index=index,
            config=config,
            alias_trie=alias_trie,
            asset_resolver=asset_resolver,
        )
        p.html_content = result.html
        p.headings = result.headings
        p.outgoing_links = result.outgoing_links
        p.broken_links = result.broken_links
        p.ambiguous_links = result.ambiguous_links
        p.unresolved_mentions = result.unresolved_mentions
        p.explicit_link_count = result.explicit_link_count
        p.rewritten_link_count = result.rewritten_link_count
        p.auto_link_count = result.auto_link_count

    _compute_incoming_links(pages, index=index)

    # Second pass: wrap with site template.
    pages_sorted = sorted(pages, key=lambda p: p.canonical_title.casefold())
    for p in pages_sorted:
        toc_html = _build_toc_html(p.headings, title=ui_labels(config.site_lang)["contents"])
        full_html = build_page_html(p, config=config, toc_html=toc_html, site_pages=pages_sorted, index=index)
        p.output_path.write_text(full_html, encoding="utf-8")

    derived_pages = _emit_derived_pages(out, config=config, pages=pages_sorted, index=index)

    _emit_assets(out)
    _emit_media_assets(media_map)
    _emit_index(out, config=config, pages=pages_sorted)
    report_path = out / "assets" / "build-report.json"
    stats = _emit_report(report_path, pages=pages_sorted, index=index, derived_pages=derived_pages)
    _emit_search_index(out / "assets" / "search-index.json", pages=pages_sorted, derived_pages=derived_pages)

    print(
        f"Built {len(pages_sorted)} pages to {out} · "
        f"explicit links: {stats.explicit_links} (rewritten {stats.rewritten_links}) · "
        f"auto links: {stats.auto_links} · "
        f"broken links: {stats.broken_links} · "
        f"ambiguous mentions: {stats.ambiguous_mentions}"
    )


def _safe_clean_output_dir(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    # Guard against dangerous deletions.
    if str(out) in ("/", str(Path.home())) or out == Path.cwd():
        raise ValueError(f"Refusing to clean unsafe output_dir: {out}")
    for child in out.iterdir():
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()


def _emit_assets(out: Path) -> None:
    assets_dir = out / "assets"
    pkg_assets = Path(__file__).parent / "assets"
    for name in ("site.css", "site.js"):
        shutil.copyfile(pkg_assets / name, assets_dir / name)


def _emit_media_assets(media_map: dict[Path, Path]) -> None:
    for src, dest in media_map.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)


def _extract_infobox(front_matter: dict[str, Any], *, config: SiteConfig) -> dict[str, object]:
    info: dict[str, object] = {}

    for key in config.infobox_frontmatter_keys:
        if key not in front_matter:
            continue
        val = front_matter.get(key)
        if val is None or val == "":
            continue
        if key == "infobox" and isinstance(val, dict):
            for k2, v2 in val.items():
                if v2 is None or v2 == "":
                    continue
                info[str(k2)] = v2
            continue
        if isinstance(val, (str, int, float, bool)):
            info[key] = str(val)
        elif isinstance(val, list):
            items = [str(x) for x in val if x is not None and str(x).strip()]
            if items:
                info[key] = items
    return info


def _extract_category(front_matter: dict[str, Any]) -> str | None:
    for key in ("type", "category"):
        val = front_matter.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def _compute_incoming_links(pages: list[Page], *, index: SiteIndex) -> None:
    for p in pages:
        p.incoming_links = []
    for p in pages:
        for l in p.outgoing_links:
            target = index.pages_by_slug.get(l.target_slug)
            if not target:
                continue
            target.incoming_links.append(l)


def _emit_index(out: Path, *, config: SiteConfig, pages: list[Page]) -> None:
    env = Environment(
        loader=PackageLoader("mdwiki", "templates"),
        autoescape=select_autoescape(["html", "xml"]),
    )
    tmpl = env.get_template("index.html")

    # Description: README first paragraph if present.
    desc = "A local static wiki generated from Markdown."
    readme = (Path.cwd() / "README.md")
    if readme.exists():
        for line in readme.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                desc = line
                break

    core_pages = sorted(pages, key=lambda p: len(p.incoming_links), reverse=True)[:10]
    build_time = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    stats = {
        "auto_links": sum(p.auto_link_count for p in pages),
        "broken_links": sum(len(p.broken_links) for p in pages),
        "ambiguous_mentions": sum(1 for p in pages for m in p.unresolved_mentions if m.reason == "ambiguous")
        + sum(len(p.ambiguous_links) for p in pages),
    }
    labels = ui_labels(config.site_lang)
    html = tmpl.render(
        site_name=config.site_name,
        site_lang=config.site_lang,
        labels=labels,
        description=desc,
        pages=pages,
        core_pages=core_pages,
        build_time=build_time,
        stats=stats,
    )
    (out / "index.html").write_text(html, encoding="utf-8")

def _emit_report(
    path: Path, *, pages: list[Page], index: SiteIndex, derived_pages: list[dict[str, str]]
) -> BuildStats:
    broken_links = [bl for p in pages for bl in p.broken_links]
    ambiguous_links = [m for p in pages for m in p.ambiguous_links]
    unresolved = [m for p in pages for m in p.unresolved_mentions]
    missing_title_pages = [
        {"slug": p.slug, "title": p.canonical_title, "source_rel": p.source_rel.as_posix()}
        for p in pages
        if p.title_source == "filename"
    ]
    alias_conflicts = [
        {
            "alias": alias,
            "candidates": [
                {"slug": slug, "title": index.pages_by_slug[slug].canonical_title}
                for slug in slugs
                if slug in index.pages_by_slug
            ],
        }
        for alias, slugs in index.alias_to_slugs.items()
        if len(slugs) > 1
    ]
    report = {
        "total_pages": len(pages),
        "explicit_links": sum(p.explicit_link_count for p in pages),
        "rewritten_links": sum(p.rewritten_link_count for p in pages),
        "auto_links": sum(p.auto_link_count for p in pages),
        "missing_title_pages": missing_title_pages,
        "alias_conflicts": alias_conflicts,
        "derived_pages": derived_pages,
        "pages": [
            {
                "slug": p.slug,
                "title": p.canonical_title,
                "source_rel": p.source_rel.as_posix(),
                "outgoing_links": len({l.target_slug for l in p.outgoing_links}),
                "incoming_links": len({l.source_slug for l in p.incoming_links}),
                "auto_links": p.auto_link_count,
                "broken_links": len(p.broken_links),
                "ambiguous_links": len(p.ambiguous_links),
                "unresolved_mentions": len(p.unresolved_mentions),
            }
            for p in pages
        ],
        "broken_links": [bl.__dict__ for bl in broken_links],
        "ambiguous_links": [m.__dict__ for m in ambiguous_links],
        "unresolved_mentions": [m.__dict__ for m in unresolved],
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    ambiguous = [m for m in unresolved if m.reason == "ambiguous"]
    missing = [m for m in unresolved if m.reason == "missing"]
    return BuildStats(
        total_pages=len(pages),
        explicit_links=sum(p.explicit_link_count for p in pages),
        rewritten_links=sum(p.rewritten_link_count for p in pages),
        auto_links=sum(p.auto_link_count for p in pages),
        broken_links=len(broken_links),
        ambiguous_mentions=len(ambiguous) + len(ambiguous_links),
        missing_mentions=len(missing),
    )


def _emit_search_index(path: Path, *, pages: list[Page], derived_pages: list[dict[str, str]]) -> None:
    payload = {
        "pages": [
            {
                "title": p.canonical_title,
                "href": f"{p.slug}.html",
                "aliases": p.aliases,
            }
            for p in pages
        ]
        + [
            {
                "title": d["title"],
                "href": d["href"],
                "aliases": [d["title"]],
            }
            for d in derived_pages
        ]
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _emit_derived_pages(out: Path, *, config: SiteConfig, pages: list[Page], index: SiteIndex) -> list[dict[str, str]]:
    labels = ui_labels(config.site_lang)
    env = Environment(
        loader=PackageLoader("mdwiki", "templates"),
        autoescape=select_autoescape(["html", "xml"]),
    )
    tmpl = env.get_template("derived.html")

    def write(slug: str, title: str, body_html: str) -> dict[str, str]:
        html = tmpl.render(
            site_name=config.site_name,
            site_lang=config.site_lang,
            labels=labels,
            title=title,
            body_html=body_html,
            site_pages=pages,
        )
        (out / f"{slug}.html").write_text(html, encoding="utf-8")
        return {"slug": slug, "title": title, "href": f"{slug}.html"}

    derived: list[dict[str, str]] = []

    # Topics (by page.category with a directory fallback).
    topics: dict[str, list[Page]] = {}
    for p in pages:
        topic = p.category
        if not topic:
            parts = p.source_rel.parts
            topic = parts[0] if len(parts) > 1 else "Pages"
        topics.setdefault(topic, []).append(p)
    for tp in topics.values():
        tp.sort(key=lambda p: p.canonical_title.casefold())

    topic_rows = sorted(((k, len(v)) for k, v in topics.items()), key=lambda x: x[0].casefold())
    topic_index_body = [
        f"<p>{escape(labels['topics'])}</p>",
        "<ul>",
    ]
    topic_slug_by_name: dict[str, str] = {}
    for name, count in topic_rows:
        slug = stable_slug_from_text("topic", name)
        topic_slug_by_name[name] = slug
        topic_index_body.append(
            f'<li><a href="{escape(slug)}.html">{escape(name)}</a> '
            f'<span class="muted">({count})</span></li>'
        )
    topic_index_body.append("</ul>")
    derived.append(write("topic-index", labels["topics"], "".join(topic_index_body)))

    for name, pages_in_topic in sorted(topics.items(), key=lambda kv: kv[0].casefold()):
        slug = topic_slug_by_name[name]
        body = [f"<p>{escape(name)}</p>", "<ul>"]
        for p in pages_in_topic:
            body.append(f'<li><a href="{escape(p.slug)}.html">{escape(p.canonical_title)}</a></li>')
        body.append("</ul>")
        derived.append(write(slug, f"{labels['topics']}: {name}", "".join(body)))

    # Table view of pages.
    table_body = [
        "<table>",
        "<thead><tr>"
        f"<th>{escape(labels['all_pages'])}</th>"
        f"<th>{escape(labels['topics'])}</th>"
        f"<th>{escape(labels['source'])}</th>"
        f"<th>{escape(labels['in_links'])}</th><th>{escape(labels['out_links'])}</th>"
        "</tr></thead>",
        "<tbody>",
    ]
    for p in pages:
        in_n = len({l.source_slug for l in p.incoming_links})
        out_n = len({l.target_slug for l in p.outgoing_links})
        table_body.append(
            "<tr>"
            f'<td><a href="{escape(p.slug)}.html">{escape(p.canonical_title)}</a></td>'
            f"<td>{escape(p.category or '')}</td>"
            f"<td class=\"muted\">{escape(p.source_rel.as_posix())}</td>"
            f"<td>{in_n}</td><td>{out_n}</td>"
            "</tr>"
        )
    table_body.append("</tbody></table>")
    derived.append(write("table-index", labels["tables"], "".join(table_body)))

    # Disambiguation pages.
    disambig_keys = sorted([k for k, v in index.alias_to_slugs.items() if len(v) > 1], key=str.casefold)
    disambig_index_body = [
        f"<p>{escape(labels['disambiguation'])}</p>",
        "<ul>",
    ]
    for key in disambig_keys:
        slug = disambiguation_slug(key)
        display = index.alias_key_to_display.get(key, key)
        disambig_index_body.append(
            f'<li><a href="{escape(slug)}.html">{escape(display)}</a> '
            f'<span class="muted">({len(index.alias_to_slugs.get(key, []))})</span></li>'
        )
    disambig_index_body.append("</ul>")
    derived.append(write("disambig-index", labels["disambiguation"], "".join(disambig_index_body)))

    for key in disambig_keys:
        slug = disambiguation_slug(key)
        display = index.alias_key_to_display.get(key, key)
        candidates = [index.pages_by_slug[s] for s in index.alias_to_slugs.get(key, []) if s in index.pages_by_slug]
        candidates.sort(key=lambda p: p.canonical_title.casefold())
        body = [
            f"<p>{escape(display)}</p>",
            "<ul>",
        ]
        for p in candidates:
            body.append(
                f'<li><a href="{escape(p.slug)}.html">{escape(p.canonical_title)}</a> '
                f'<span class="muted">({escape(p.source_rel.as_posix())})</span></li>'
            )
        body.append("</ul>")
        derived.append(write(slug, f"{labels['disambiguation']}: {display}", "".join(body)))

    return derived

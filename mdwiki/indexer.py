from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .models import Page
from .normalize import normalize_key, normalize_preserve_len, strip_parens_suffix


@dataclass(frozen=True)
class SiteIndex:
    pages_by_slug: dict[str, Page]
    pages_by_source: dict[Path, Page]
    alias_to_slugs: dict[str, list[str]]
    alias_scan_to_slugs: dict[str, list[str]]
    alias_key_to_display: dict[str, str]
    alias_key_to_variants: dict[str, list[str]]


def build_site_index(pages: list[Page]) -> SiteIndex:
    pages_by_slug = {p.slug: p for p in pages}
    pages_by_source = {p.source_path.resolve(): p for p in pages}

    alias_to_slugs: dict[str, list[str]] = {}
    alias_scan_to_slugs: dict[str, list[str]] = {}
    alias_key_to_display: dict[str, str] = {}
    alias_key_to_variants: dict[str, list[str]] = {}

    for p in pages:
        for alias in p.aliases:
            key = normalize_key(alias)
            if key:
                alias_key_to_display.setdefault(key, alias)
                alias_key_to_variants.setdefault(key, [])
                if alias not in alias_key_to_variants[key]:
                    alias_key_to_variants[key].append(alias)

                alias_to_slugs.setdefault(key, [])
                if p.slug not in alias_to_slugs[key]:
                    alias_to_slugs[key].append(p.slug)

            scan_key = normalize_preserve_len(alias)
            if scan_key.strip():
                alias_scan_to_slugs.setdefault(scan_key, [])
                if p.slug not in alias_scan_to_slugs[scan_key]:
                    alias_scan_to_slugs[scan_key].append(p.slug)

            weak = strip_parens_suffix(alias)
            if weak and weak != alias:
                wkey = normalize_key(weak)
                if wkey:
                    alias_to_slugs.setdefault(wkey, [])
                    if p.slug not in alias_to_slugs[wkey]:
                        alias_to_slugs[wkey].append(p.slug)

                wscan = normalize_preserve_len(weak)
                if wscan.strip():
                    alias_scan_to_slugs.setdefault(wscan, [])
                    if p.slug not in alias_scan_to_slugs[wscan]:
                        alias_scan_to_slugs[wscan].append(p.slug)

    return SiteIndex(
        pages_by_slug=pages_by_slug,
        pages_by_source=pages_by_source,
        alias_to_slugs=alias_to_slugs,
        alias_scan_to_slugs=alias_scan_to_slugs,
        alias_key_to_display=alias_key_to_display,
        alias_key_to_variants=alias_key_to_variants,
    )

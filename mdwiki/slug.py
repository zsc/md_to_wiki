from __future__ import annotations

import hashlib
import re
import unicodedata
from pathlib import Path

_NON_SLUG_RE = re.compile(r"[^a-z0-9-]+")
_DASH_RE = re.compile(r"-{2,}")


def slugify_ascii(text: str) -> str:
    s = unicodedata.normalize("NFKC", text)
    s = s.casefold()
    s = s.replace("/", "-").replace("\\", "-")
    s = re.sub(r"\s+", "-", s)
    s = _NON_SLUG_RE.sub("-", s)
    s = _DASH_RE.sub("-", s)
    s = s.strip("-")
    return s


def slugify_readable(text: str) -> str:
    """
    A readable slug that keeps Unicode letters (e.g. CJK) while staying file/URL friendly.
    """
    s = unicodedata.normalize("NFKC", text)
    s = s.casefold()
    s = s.replace("/", "-").replace("\\", "-")
    out: list[str] = []
    prev_dash = False
    for ch in s:
        if ch.isalnum():
            out.append(ch)
            prev_dash = False
            continue
        if ch in ("-", "_"):
            if out and not prev_dash:
                out.append("-")
                prev_dash = True
            continue
        if ch.isspace() or ch in (".", ",", ":", ";", "!", "?", "(", ")", "[", "]", "{", "}", "+", "="):
            if out and not prev_dash:
                out.append("-")
                prev_dash = True
            continue
        if out and not prev_dash:
            out.append("-")
            prev_dash = True
    slug = "".join(out).strip("-")
    slug = _DASH_RE.sub("-", slug)
    return slug


def stable_slug_from_relpath(relpath: Path) -> str:
    """
    Stable, URL-safe slug derived from a page's source relative path.
    Always includes a short hash suffix to avoid collisions and to keep stability.
    """
    rel_posix = relpath.as_posix()
    base = rel_posix.rsplit(".", 1)[0] if rel_posix.lower().endswith(".md") else rel_posix
    digest = hashlib.sha1(rel_posix.encode("utf-8")).hexdigest()[:8]
    readable = slugify_readable(base)
    if readable:
        readable = readable[:80]
        return f"{readable}-{digest}"
    return digest


def output_html_filename(slug: str) -> str:
    return f"{slug}.html"


def stable_slug_from_text(prefix: str, text: str) -> str:
    """
    Stable slug derived from arbitrary text (used for derived pages).
    """
    key = unicodedata.normalize("NFKC", text).casefold().strip()
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]
    readable = slugify_readable(text)
    if readable:
        readable = readable[:60]
        return f"{prefix}-{readable}-{digest}"
    return f"{prefix}-{digest}"


def disambiguation_slug(alias_key: str) -> str:
    """
    Stable slug for a disambiguation page keyed by a normalized alias key.
    """
    return stable_slug_from_text("disambig", alias_key)

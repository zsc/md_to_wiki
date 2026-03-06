from __future__ import annotations

import re
import unicodedata

_SPACE_RE = re.compile(r"\s+")

_PUNCT_EQUIV = {
    "，": ",",
    "。": ".",
    "：": ":",
    "；": ";",
    "！": "!",
    "？": "?",
    "（": "(",
    "）": ")",
    "【": "[",
    "】": "]",
    "“": '"',
    "”": '"',
    "‘": "'",
    "’": "'",
    "、": ",",
}


def normalize_key(text: str) -> str:
    """
    Canonical normalization for indexing / equality.
    Not length-preserving.
    """
    s = unicodedata.normalize("NFKC", text)
    s = s.casefold().strip()
    s = "".join(_PUNCT_EQUIV.get(ch, ch) for ch in s)
    s = _SPACE_RE.sub(" ", s)
    return s


def strip_parens_suffix(text: str) -> str:
    """
    Weak normalization: remove a trailing parenthesized suffix.
    Example: 'Foo (library)' -> 'Foo'
    """
    s = text.strip()
    m = re.match(r"^(.*?)[\s]*[\(\[][^)\]]+[\)\]][\s]*$", s)
    if not m:
        return s
    base = m.group(1).strip()
    return base if base else s


def normalize_preserve_len(text: str) -> str:
    """
    Length-preserving normalization for scanning mentions inside text.
    Ensures positions in the normalized string align with the original string.
    """
    out_chars: list[str] = []
    for ch in text:
        if ch.isspace():
            out_chars.append(" ")
            continue
        mapped = _PUNCT_EQUIV.get(ch)
        if mapped is not None:
            out_chars.append(mapped)
            continue
        if "A" <= ch <= "Z":
            out_chars.append(chr(ord(ch) + 32))
            continue
        # Best-effort NFKC for single codepoint only if it doesn't expand.
        nfkc = unicodedata.normalize("NFKC", ch)
        out_chars.append(nfkc if len(nfkc) == 1 else ch)
    return "".join(out_chars)


def is_latinish(text: str) -> bool:
    for ch in text:
        if ord(ch) < 128:
            continue
        if ch.isspace():
            continue
        return False
    return True


def is_word_char(ch: str) -> bool:
    return ("a" <= ch <= "z") or ("0" <= ch <= "9") or (ch == "_")


from __future__ import annotations

from markdown_it.rules_inline import StateInline
from markdown_it.token import Token


def wikilinks_plugin(md) -> None:
    md.inline.ruler.before("link", "wikilinks", _wikilink_rule)


def _wikilink_rule(state: StateInline, silent: bool) -> bool:
    pos = state.pos
    src = state.src
    if pos + 4 > len(src) or src[pos : pos + 2] != "[[":
        return False
    end = src.find("]]", pos + 2)
    if end == -1:
        return False

    inner = src[pos + 2 : end]
    if "\n" in inner:
        return False
    inner = inner.strip()
    if not inner:
        return False

    if silent:
        return True

    target = inner
    label = inner
    if "|" in inner:
        left, right = inner.split("|", 1)
        left = left.strip()
        right = right.strip()
        if left:
            target = left
        if right:
            label = right

    token = state.push("link_open", "a", 1)
    token.attrSet("href", target)
    token.attrSet("data-mdwiki", "wikilink")

    text = Token("text", "", 0)
    text.content = label
    state.tokens.append(text)

    state.push("link_close", "a", -1)

    state.pos = end + 2
    return True


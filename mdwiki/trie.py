from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class _TrieNode:
    children: dict[str, "_TrieNode"] = field(default_factory=dict)
    outputs: list[str] = field(default_factory=list)  # alias strings (normalized scan keys)


class AliasTrie:
    def __init__(self) -> None:
        self._root = _TrieNode()
        self._max_len = 0

    @property
    def max_len(self) -> int:
        return self._max_len

    def add(self, alias_scan_key: str) -> None:
        node = self._root
        for ch in alias_scan_key:
            node = node.children.setdefault(ch, _TrieNode())
        if alias_scan_key not in node.outputs:
            node.outputs.append(alias_scan_key)
        self._max_len = max(self._max_len, len(alias_scan_key))

    def longest_match_at(self, text: str, start: int) -> str | None:
        """
        Return the longest alias that matches text[start:].
        """
        node = self._root
        best: str | None = None
        i = start
        limit = min(len(text), start + self._max_len)
        while i < limit:
            ch = text[i]
            if ch not in node.children:
                break
            node = node.children[ch]
            if node.outputs:
                # There can be multiple outputs with same end; choose longest.
                best = max(node.outputs, key=len)
            i += 1
        return best


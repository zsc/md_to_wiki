from __future__ import annotations

from pathlib import Path


def discover_markdown_files(
    source_dir: Path, *, ignore_dirs: tuple[str, ...], ignore_files: tuple[str, ...]
) -> list[Path]:
    paths: list[Path] = []
    ignore_dirs_set = set(ignore_dirs)
    ignore_files_set = set(ignore_files)
    for p in source_dir.rglob("*.md"):
        if any(part in ignore_dirs_set for part in p.parts):
            continue
        if p.name in ignore_files_set:
            continue
        paths.append(p)
    return sorted(paths)


from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class SiteConfig:
    site_name: str = "My Wiki"
    site_lang: str = "en"
    source_dir: Path = Path("content")
    output_dir: Path = Path("html")
    base_url: str = "./"

    auto_link_plain_mentions: bool = True
    max_auto_links_per_paragraph: int = 3

    infobox_frontmatter_keys: tuple[str, ...] = ("infobox", "type", "status", "created")

    ignore_dirs: tuple[str, ...] = (".git", "node_modules", "__pycache__", ".pytest_cache")
    ignore_files: tuple[str, ...] = ()

    @staticmethod
    def from_yaml(path: Path) -> "SiteConfig":
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            raise ValueError(f"Config must be a YAML mapping, got: {type(data).__name__}")

        kwargs: dict[str, Any] = {}
        for key in (
            "site_name",
            "site_lang",
            "source_dir",
            "output_dir",
            "base_url",
            "auto_link_plain_mentions",
            "max_auto_links_per_paragraph",
            "infobox_frontmatter_keys",
            "ignore_dirs",
            "ignore_files",
        ):
            if key not in data:
                continue
            kwargs[key] = data[key]

        if "source_dir" in kwargs:
            kwargs["source_dir"] = Path(str(kwargs["source_dir"]))
        if "output_dir" in kwargs:
            kwargs["output_dir"] = Path(str(kwargs["output_dir"]))
        if "infobox_frontmatter_keys" in kwargs:
            kwargs["infobox_frontmatter_keys"] = tuple(map(str, kwargs["infobox_frontmatter_keys"] or ()))
        if "ignore_dirs" in kwargs:
            kwargs["ignore_dirs"] = tuple(map(str, kwargs["ignore_dirs"] or ()))
        if "ignore_files" in kwargs:
            kwargs["ignore_files"] = tuple(map(str, kwargs["ignore_files"] or ()))

        return replace(SiteConfig(), **kwargs)

    def with_overrides(self, **kwargs: Any) -> "SiteConfig":
        return replace(self, **kwargs)

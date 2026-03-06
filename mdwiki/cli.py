from __future__ import annotations

import argparse
from pathlib import Path

from .build import build_site
from .config import SiteConfig


def _build_cmd(args: argparse.Namespace) -> int:
    if args.config:
        config = SiteConfig.from_yaml(Path(args.config))
    else:
        config = SiteConfig()

    if args.src is not None:
        config = config.with_overrides(source_dir=Path(args.src))
    if args.out is not None:
        config = config.with_overrides(output_dir=Path(args.out))
    if args.site_name is not None:
        config = config.with_overrides(site_name=args.site_name)

    build_site(config)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mdwiki")
    sub = parser.add_subparsers(dest="cmd", required=True)

    build = sub.add_parser("build", help="Build static HTML wiki")
    build.add_argument("--config", help="Path to YAML config (optional)")
    build.add_argument("--src", help="Source directory containing Markdown files")
    build.add_argument("--out", help="Output directory for generated site")
    build.add_argument("--site-name", help="Override site_name")
    build.set_defaults(func=_build_cmd)

    args = parser.parse_args(argv)
    return int(args.func(args))


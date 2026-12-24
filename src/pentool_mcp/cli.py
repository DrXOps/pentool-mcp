"""Minimal CLI entry point for pentool-mcp (serve).

The full install/browser/skills/doctor/pro CLI arrives in M7. This module
provides the `serve` command used by the live stdio smoke tests and the
`pentool-mcp` console script.
"""

from __future__ import annotations

import argparse
import sys

from pentool_mcp import __version__


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pentool-mcp", description="Pentool Agent MCP server")
    parser.add_argument("--config", default=None, help="Path to the Pentool configuration file.")
    parser.add_argument("--version", action="version", version=f"pentool-mcp {__version__}")
    sub = parser.add_subparsers(dest="command")
    serve = sub.add_parser("serve", help="Run the Agent MCP server over stdio.")
    serve.add_argument("--project", dest="project_path", default=None, help="Project database path.")
    serve.add_argument("--db", dest="db_path", default=None, help="Alias for --project.")
    serve.add_argument("--read-only", action=argparse.BooleanOptionalAction, default=True)
    serve.add_argument("--allow-active", action="store_true", default=False)
    serve.add_argument("--unsafe-any-host", action="store_true", default=False)
    serve.add_argument("--tool", dest="tools", action="append", default=[])
    serve.add_argument("--export-dir", default=None)
    skills = sub.add_parser("skills", help="Inspect bundled agent skills.")
    skills_sub = skills.add_subparsers(dest="skills_command")
    skills_sub.add_parser("list", help="List bundled skills.")
    return parser


def _load_config(config_path: str | None) -> None:
    from pentool.core.config import Config, get_config, set_config
    from pentool.core.logging import setup_logging

    cfg = Config.load(config_path) if config_path else get_config()
    if config_path:
        set_config(cfg)
    setup_logging(cfg.log_file, cfg.log_level)


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "skills":
        if args.skills_command != "list":
            print("usage: pentool-mcp skills list", file=sys.stderr)
            return 2
        from pentool_mcp.skills import list_skills

        skills = list_skills()
        if not skills:
            print("pentool-mcp: no bundled skills found", file=sys.stderr)
            return 1
        for skill in skills:
            print(f"{skill['name']}: {skill['description']}")
        return 0
    if args.command != "serve":
        parser.print_help()
        return 0
    _load_config(args.config)
    from pentool_mcp.server import serve
    from pentool_mcp.tools import TOOLS

    allowlist: list[str] | None = None
    if args.tools:
        allowlist = []
        for chunk in args.tools:
            for name in chunk.split(","):
                name = name.strip()
                if name and name not in allowlist:
                    allowlist.append(name)
        known = {t["name"] for t in TOOLS}
        unknown = [name for name in allowlist if name not in known]
        if unknown:
            print(
                f"mcp: unknown tool(s): {', '.join(unknown)} (use --tool with a name from tools/list)",
                file=sys.stderr,
            )
            raise SystemExit(2)
    read_only = bool(args.read_only) and not bool(args.allow_active)
    serve(
        db_path=args.db_path or args.project_path,
        read_only=read_only,
        allow_active=args.allow_active,
        unsafe_any_host=args.unsafe_any_host,
        allowlist=allowlist,
        export_dir=args.export_dir,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

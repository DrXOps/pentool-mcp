"""CLI entry point for pentool-mcp: serve, install, update, browser, skills, doctor, pro."""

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

    install = sub.add_parser("install", help="Install skills and MCP config for a harness.")
    install.add_argument(
        "--harness", default="claude-code", help="Harness id (claude-code, cursor, codex, dsh or auto)."
    )
    install.add_argument("--dir", dest="target_dir", default=".", help="Project directory to install into.")
    install.add_argument("--dry-run", action="store_true", help="Print the plan without writing files.")
    install.add_argument("--mode", choices=("native", "wsl", "docker"), default="native")
    install.add_argument("--project-dir", default=None, help="Project data directory (defaults to --dir).")
    install.add_argument("--image", default=None, help="Docker image (docker mode).")
    install.add_argument("--yes", "-y", action="store_true", help="Non-interactive (accepted for scripts).")

    update = sub.add_parser("update", help="Show package/skills update guidance.")
    update.add_argument("--dry-run", action="store_true")

    browser = sub.add_parser("browser", help="Inspect or install the optional Lightpanda browser.")
    browser_sub = browser.add_subparsers(dest="browser_command")
    browser_install = browser_sub.add_parser("install", help="Install Lightpanda (Linux/WSL only).")
    browser_install.add_argument("--yes", "-y", action="store_true", help="Consent to the ~150 MiB download.")
    browser_sub.add_parser("status", help="Report Lightpanda binary availability.")

    skills = sub.add_parser("skills", help="Inspect or install bundled agent skills.")
    skills_sub = skills.add_subparsers(dest="skills_command")
    skills_sub.add_parser("list", help="List bundled skills.")
    skills_install = skills_sub.add_parser("install", help="Copy bundled skills into a project.")
    skills_install.add_argument(
        "--harness", default="claude-code", help="Harness id (claude-code, cursor, codex, dsh or auto)."
    )
    skills_install.add_argument("--dir", dest="target_dir", default=".")
    skills_install.add_argument("--dry-run", action="store_true")
    skills_install.add_argument("--yes", "-y", action="store_true")

    doctor = sub.add_parser("doctor", help="Check the environment (python, core, browser, license).")
    doctor.add_argument("--project", default=None, help="Optional project database path to check.")

    pro = sub.add_parser("pro", help="PRO package installation helpers.")
    pro_sub = pro.add_subparsers(dest="pro_command")
    pro_install = pro_sub.add_parser("install", help="Install pentool-pro wheels after a license check.")
    pro_install.add_argument("--key", default=None, help="License key (never logged).")
    pro_install.add_argument("--dry-run", action="store_true", help="Print the install plan without downloading.")
    pro_install.add_argument(
        "--version", default=None, help="PRO release version (default 0.7.0, matches the pentool-core train)."
    )
    pro_install.add_argument("--repo", default=None, help="GitHub repository with the private PRO release.")
    pro_install.add_argument(
        "--from-dir", default=None, help="Install wheels from a local directory (offline, skips GitHub)."
    )
    pro_install.add_argument("--with-tui", action="store_true", help="Also install pentool-pro-tui (TUI screens).")
    return parser


def _load_config(config_path: str | None) -> None:
    from pentool.core.config import Config, get_config, set_config
    from pentool.core.logging import setup_logging

    cfg = Config.load(config_path) if config_path else get_config()
    if config_path:
        set_config(cfg)
    setup_logging(cfg.log_file, cfg.log_level)


def _cmd_serve(args: argparse.Namespace) -> int:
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
            return 2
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


def _cmd_install(args: argparse.Namespace) -> int:
    from pentool_mcp import install

    try:
        plan = install.install_harness(
            args.harness,
            args.target_dir,
            dry_run=args.dry_run,
            mode=args.mode,
            project_dir=args.project_dir,
            image=args.image,
        )
    except (ValueError, FileNotFoundError, OSError) as exc:
        print(f"pentool-mcp: {exc}", file=sys.stderr)
        return 2
    print(install.format_plan(plan))
    return 0


def _cmd_skills(args: argparse.Namespace) -> int:
    from pentool_mcp import install

    if args.skills_command == "list":
        from pentool_mcp.skills import list_skills

        skills = list_skills()
        if not skills:
            print("pentool-mcp: no bundled skills found", file=sys.stderr)
            return 1
        for skill in skills:
            print(f"{skill['name']}: {skill['description']}")
        return 0
    if args.skills_command == "install":
        try:
            plan = install.install_skills(args.harness, args.target_dir, dry_run=args.dry_run)
        except (ValueError, FileNotFoundError, OSError) as exc:
            print(f"pentool-mcp: {exc}", file=sys.stderr)
            return 2
        print(
            install.format_plan(plan, title="skills install plan (dry-run):" if args.dry_run else "skills installed:")
        )
        return 0
    print("usage: pentool-mcp skills {list,install}", file=sys.stderr)
    return 2


def _cmd_browser(args: argparse.Namespace) -> int:
    from pentool_mcp import install

    if args.browser_command == "status":
        print(install.browser_status_line())
        return 0
    if args.browser_command == "install":
        _installed, message = install.browser_install(auto_yes=bool(getattr(args, "yes", False)))
        print(message)
        return 0
    print("usage: pentool-mcp browser {install,status}", file=sys.stderr)
    return 2


def _cmd_doctor(args: argparse.Namespace) -> int:
    from pentool_mcp import install

    lines, healthy = install.doctor_lines(args.project)
    print("doctor:")
    for line in lines:
        print(f"  {line}")
    return 0 if healthy else 1


def _cmd_pro(args: argparse.Namespace) -> int:
    from pentool_mcp import install

    if args.pro_command != "install":
        print(
            "usage: pentool-mcp pro install [--key KEY] [--dry-run] [--version VER] [--repo R] "
            "[--from-dir DIR] [--with-tui]",
            file=sys.stderr,
        )
        return 2
    try:
        plan = install.install_pro(
            key=args.key,
            version=args.version or install.PRO_VERSION_DEFAULT,
            repo=args.repo or install.PRO_REPO_DEFAULT,
            from_dir=args.from_dir,
            with_tui=bool(args.with_tui),
            dry_run=bool(args.dry_run),
        )
    except install.ProInstallError as exc:
        print(f"pro: {exc}", file=sys.stderr)
        return 2
    print(install.format_pro_plan(plan))
    return 0


def _cmd_update(args: argparse.Namespace) -> int:
    print(f"pentool-mcp {__version__} — update")
    if args.dry_run:
        print("update plan (dry-run): package, skills and bundled docs corpus (no network in dry-run)")
        return 0
    print("update: run `uv tool install --upgrade pentool-mcp` or `python -m pip install -U pentool-mcp`;")
    print("skills and docs corpus ship with the package and are refreshed by `pentool-mcp install`.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "serve":
        return _cmd_serve(args)
    if args.command == "install":
        return _cmd_install(args)
    if args.command == "skills":
        return _cmd_skills(args)
    if args.command == "browser":
        return _cmd_browser(args)
    if args.command == "doctor":
        return _cmd_doctor(args)
    if args.command == "pro":
        return _cmd_pro(args)
    if args.command == "update":
        return _cmd_update(args)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

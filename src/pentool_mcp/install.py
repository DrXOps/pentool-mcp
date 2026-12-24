"""Installation, harness-copying and doctor helpers for pentool-mcp (M7)."""

from __future__ import annotations

import importlib.metadata
import json
import os
import platform
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from pentool_mcp import __version__
from pentool_mcp.skills import HARNESSES_DIR, REPO_ROOT, SKILLS_DIR, list_skills

LICENSE_PATH = Path.home() / ".pentool" / "license.dat"
DEFAULT_IMAGE = f"ghcr.io/drxops/pentool-mcp:{__version__}"
DEFAULT_PROJECT_DB = "pentool.db"


def license_present() -> bool:
    """Presence check only — never reads license contents or logs secrets."""
    try:
        return (Path.home() / ".pentool" / "license.dat").is_file()
    except OSError:
        return False


def _core_lightpanda():
    try:
        from pentool.utils import lightpanda

        return lightpanda
    except Exception:
        return None


def find_lightpanda_binary() -> str | None:
    core = _core_lightpanda()
    if core is not None:
        try:
            return core.find_lightpanda_binary()
        except Exception:
            pass
    env_value = os.environ.get("LIGHTPANDA_BIN", "").strip()
    if env_value:
        candidate = Path(env_value).expanduser()
        if candidate.is_file():
            return str(candidate)
    found = shutil.which("lightpanda")
    return found or None


def platform_supported() -> bool:
    core = _core_lightpanda()
    if core is not None:
        try:
            return bool(core.platform_supported())
        except Exception:
            pass
    return sys.platform.startswith("linux")


def browser_install(auto_yes: bool = False) -> tuple[bool, str]:
    """Run the core Lightpanda consent/bootstrap policy without network on non-Linux."""
    binary = find_lightpanda_binary()
    if binary:
        return True, f"browser: present ({binary})"
    if not platform_supported():
        return (
            False,
            "browser: unavailable (platform) — Lightpanda JS rendering is available in Linux/WSL only; "
            "plain HTTP fallback is used on Windows/macOS.",
        )
    core = _core_lightpanda()
    if core is None:
        return False, "browser: unavailable (core lightpanda helper missing); plain HTTP fallback remains active"
    try:
        installed = bool(core.ensure_lightpanda_with_consent(auto_yes=auto_yes))
    except Exception as exc:  # noqa: BLE001
        return False, f"browser: install failed ({type(exc).__name__}); plain HTTP fallback remains active"
    if installed:
        found = find_lightpanda_binary()
        return True, f"browser: installed ({found or 'lightpanda'})"
    return False, "browser: not installed; Lightpanda JS rendering needs Linux/WSL; plain HTTP fallback remains active"


def available_harnesses() -> list[str]:
    if not HARNESSES_DIR.is_dir():
        return []
    return sorted(path.parent.name for path in HARNESSES_DIR.glob("*/manifest.json"))


def resolve_harness(name: str) -> str:
    harnesses = available_harnesses()
    if name == "auto":
        if "claude-code" in harnesses:
            return "claude-code"
        if len(harnesses) == 1:
            return harnesses[0]
        raise ValueError(f"unknown harness 'auto'; available: {', '.join(harnesses) or 'none'}")
    if name not in harnesses:
        raise ValueError(f"unknown harness {name!r}; available: {', '.join(harnesses) or 'none'}")
    return name


def safe_target(base: Path, relative: str) -> Path:
    """Resolve *relative* under *base*, refusing absolute paths and `..` traversal."""
    if not relative or str(relative).strip() == "":
        raise ValueError("empty install target path")
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"unsafe install target {relative!r}")
    base_resolved = base.resolve()
    target = (base_resolved / rel).resolve()
    if target != base_resolved and base_resolved not in target.parents:
        raise ValueError(f"install target escapes base directory: {relative!r}")
    return target


def _skill_source(from_rel: str) -> Path:
    rel = Path(from_rel)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"unsafe skill source {from_rel!r}")
    if rel.parts and rel.parts[0] == "skills":
        candidate = SKILLS_DIR.joinpath(*rel.parts[1:])
        if candidate.exists():
            return candidate
    repo_candidate = REPO_ROOT / rel
    if repo_candidate.exists():
        return repo_candidate
    packaged = HARNESSES_DIR.parent / "skills"
    packaged_candidate = packaged.joinpath(*rel.parts[1:]) if rel.parts and rel.parts[0] == "skills" else packaged / rel
    if packaged_candidate.exists():
        return packaged_candidate
    raise FileNotFoundError(f"manifest source not found: {from_rel!r}")


def load_manifest(harness: str) -> dict[str, Any]:
    harness = resolve_harness(harness)
    path = HARNESSES_DIR / harness / "manifest.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("harness") != harness:
        raise ValueError(f"manifest harness mismatch: {data.get('harness')!r} != {harness!r}")
    mcp_config = data.get("mcp_config")
    if not isinstance(mcp_config, str):
        raise ValueError(f"manifest {harness}: missing mcp_config")
    safe_target(Path("."), mcp_config)
    files = data.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError(f"manifest {harness}: files must be a non-empty list")
    for entry in files:
        if not isinstance(entry, dict):
            raise ValueError(f"manifest {harness}: invalid file entry")
        source = entry.get("from")
        target = entry.get("to")
        if not isinstance(source, str) or not isinstance(target, str):
            raise ValueError(f"manifest {harness}: file entry needs string from/to")
        _skill_source(source)
        safe_target(Path("."), target)
    return data


def _windows_path_to_wsl(text: str) -> str:
    """Convert `C:\\...` / `D:/...` to `/mnt/c/...`; leave POSIX paths unchanged."""
    match = re.match(r"^([A-Za-z]):[\\/](.*)$", text)
    if match:
        return f"/mnt/{match.group(1).lower()}/" + match.group(2).replace("\\", "/")
    return text.replace("\\", "/")


def _to_wsl_path(path: Path) -> str:
    return _windows_path_to_wsl(str(path.resolve()))


def build_mcp_config(
    *,
    mode: str,
    project_db: Path,
    project_dir: Path,
    image: str | None = None,
) -> dict[str, Any]:
    """Return the harness `.mcp.json` snippet for the chosen supply mode (no secrets)."""
    if mode == "native":
        return {
            "mcpServers": {
                "pentool": {
                    "command": "pentool-mcp",
                    "args": ["serve", "--project", str(project_db), "--read-only"],
                    "env": {"PENTOOL_LOG_LEVEL": "INFO"},
                }
            }
        }
    if mode == "wsl":
        wsl_db = _to_wsl_path(project_db)
        command = f"exec ~/.local/bin/pentool-mcp serve --project {wsl_db} --read-only"
        return {
            "mcpServers": {
                "pentool": {
                    "command": "wsl.exe",
                    "args": ["-e", "bash", "-lc", command],
                }
            }
        }
    if mode == "docker":
        data_dir = project_dir.resolve().as_posix()
        license_file = (Path.home() / ".pentool" / "license.dat").resolve().as_posix()
        args = [
            "run",
            "-i",
            "--rm",
            "-v",
            f"{data_dir}:/data",
            "-v",
            f"{license_file}:/run/secrets/pentool-license:ro",
            image or DEFAULT_IMAGE,
            "serve",
            "--project",
            f"/data/{DEFAULT_PROJECT_DB}",
            "--read-only",
            "--export-dir",
            "/data/exports",
        ]
        return {"mcpServers": {"pentool": {"command": "docker", "args": args}}}
    raise ValueError(f"unknown mode {mode!r}; expected native, wsl or docker")


def _copy_tree(source: Path, target: Path) -> list[Path]:
    written: list[Path] = []
    if source.is_dir():
        for child in sorted(source.rglob("*")):
            if child.is_file():
                dest = target / child.relative_to(source)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(child, dest)
                written.append(dest)
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        written.append(target)
    return written


def install_harness(
    harness: str,
    target_dir: str | Path,
    *,
    dry_run: bool = False,
    mode: str = "native",
    project_dir: str | None = None,
    image: str | None = None,
) -> dict[str, Any]:
    if mode not in ("native", "wsl", "docker"):
        raise ValueError(f"unknown mode {mode!r}; expected native, wsl or docker")
    resolved = resolve_harness(harness)
    manifest = load_manifest(resolved)
    base = Path(target_dir).expanduser().resolve()
    if base.exists() and not base.is_dir():
        raise ValueError(f"install target is not a directory: {base}")
    project_base = Path(project_dir).expanduser().resolve() if project_dir else base
    project_db = project_base / DEFAULT_PROJECT_DB
    skill_entries: list[dict[str, str]] = []
    for entry in manifest["files"]:
        target = safe_target(base, entry["to"])
        skill_entries.append({"from": entry["from"], "to": entry["to"], "target": str(target)})
    mcp_rel = manifest["mcp_config"]
    mcp_target = safe_target(base, mcp_rel)
    config = build_mcp_config(mode=mode, project_db=project_db, project_dir=project_base, image=image)
    plan: dict[str, Any] = {
        "package": f"pentool-mcp {__version__}",
        "harness": resolved,
        "mode": mode,
        "target_dir": str(base),
        "project_db": str(project_db),
        "skills": skill_entries,
        "mcp_config": mcp_rel,
        "mcp_target": str(mcp_target),
        "browser": find_lightpanda_binary(),
        "platform_supported": platform_supported(),
        "license": license_present(),
        "dry_run": dry_run,
        "mcp_config_data": config,
        "written": [],
    }
    if dry_run:
        return plan
    written: list[str] = []
    for entry in skill_entries:
        source = _skill_source(entry["from"])
        target = Path(entry["target"])
        if target.exists() and target.is_file():
            target = target.parent
        for item in _copy_tree(source, target):
            written.append(str(item.relative_to(base).as_posix()))
    mcp_target.parent.mkdir(parents=True, exist_ok=True)
    mcp_target.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    written.append(mcp_rel)
    plan["written"] = written
    return plan


def install_skills(harness: str, target_dir: str | Path, *, dry_run: bool = False) -> dict[str, Any]:
    """Copy only the manifest's skill directories (no MCP config)."""
    plan = install_harness(harness, target_dir, dry_run=True)
    if dry_run:
        return plan
    base = Path(plan["target_dir"])
    written: list[str] = []
    for entry in plan["skills"]:
        source = _skill_source(entry["from"])
        target = Path(entry["target"])
        for item in _copy_tree(source, target):
            written.append(str(item.relative_to(base).as_posix()))
    plan["dry_run"] = False
    plan["written"] = written
    return plan


def format_plan(plan: dict[str, Any], *, title: str | None = None) -> str:
    header = title or ("install plan (dry-run):" if plan.get("dry_run") else "installed:")
    lines = [header]
    lines.append(f"  package: {plan['package']} (depends on pentool-core)")
    lines.append(f"  harness: {plan['harness']}")
    lines.append(f"  mode: {plan['mode']}")
    lines.append(f"  target: {plan['target_dir']}")
    lines.append(f"  project db: {plan['project_db']}")
    for entry in plan["skills"]:
        lines.append(f"  skills: {entry['from']} -> {entry['to']}")
    lines.append(f"  mcp config: {plan['mcp_config']}")
    server = (plan.get("mcp_config_data") or {}).get("mcpServers", {}).get("pentool", {})
    if server:
        args = " ".join(str(part) for part in server.get("args", []))
        lines.append(f"  mcp server: {server.get('command', '')} {args}".rstrip())
    if plan.get("browser"):
        lines.append(f"  browser: present ({plan['browser']})")
    elif not plan.get("platform_supported", True):
        lines.append(
            "  browser: unavailable (platform; Lightpanda JS rendering is Linux/WSL only; plain HTTP fallback)"
        )
    else:
        lines.append("  browser: unavailable (optional; plain HTTP fallback; run `pentool-mcp browser install`)")
    if plan.get("license"):
        lines.append("  PRO: license detected (pentool-pro install is stubbed until M11)")
    else:
        lines.append("  PRO: skipped (no license)")
    if not plan.get("dry_run") and plan.get("written"):
        for path in plan["written"]:
            lines.append(f"  wrote: {path}")
    return "\n".join(lines)


def browser_status_line() -> str:
    binary = find_lightpanda_binary()
    if binary:
        return f"browser: present ({binary})"
    if not platform_supported():
        return "browser: unavailable (platform)"
    return "browser: unavailable (not installed; plain HTTP fallback)"


def doctor_lines(project_path: str | None = None) -> tuple[list[str], bool]:
    python_ok = sys.version_info >= (3, 10)
    lines = [f"python: {platform.python_version()} ({'ok' if python_ok else 'requires >=3.10'})"]
    core_ok = False
    core_version = "missing"
    try:
        import pentool.core  # noqa: F401

        core_ok = True
        try:
            core_version = importlib.metadata.version("pentool-core")
        except importlib.metadata.PackageNotFoundError:
            import pentool

            core_version = getattr(pentool, "__version__", "unknown")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"pentool-core: missing ({type(exc).__name__})")
    else:
        lines.append(f"pentool-core: {core_version} (ok)")
    skills = list_skills()
    skills_ok = bool(skills)
    lines.append(f"skills: {len(skills)} bundled ({'ok' if skills_ok else 'missing'})")
    harnesses = available_harnesses()
    lines.append(f"harnesses: {len(harnesses)} manifest(s) ({', '.join(harnesses) or 'none'})")
    lines.append(browser_status_line())
    lines.append("license: present" if license_present() else "license: absent (PRO tools disabled)")
    if project_path:
        db_path = Path(project_path).expanduser()
        lines.append(f"db: {db_path} ({'present' if db_path.is_file() else 'not found'})")
    else:
        lines.append("db: not configured")
    return lines, bool(python_ok and core_ok and skills_ok)

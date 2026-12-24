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
    if rel.parts and rel.parts[0] == "harnesses":
        packaged_candidate = HARNESSES_DIR.joinpath(*rel.parts[1:])
    elif rel.parts and rel.parts[0] == "skills":
        packaged_candidate = packaged.joinpath(*rel.parts[1:])
    else:
        packaged_candidate = packaged / rel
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
        mode = entry.get("mode", "copy")
        if mode not in ("copy", "append"):
            raise ValueError(f"manifest {harness}: unsupported file mode {mode!r}")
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


BLOCK_START = "<!-- pentool:start -->"
BLOCK_END = "<!-- pentool:end -->"


def _append_block(source: Path, target: Path, base: Path) -> list[str]:
    """Merge a marked block from *source* into *target*, replacing it on re-install."""
    block = source.read_text(encoding="utf-8").strip("\n") + "\n"
    if BLOCK_START not in block or BLOCK_END not in block:
        raise ValueError(f"append block source must contain {BLOCK_START} and {BLOCK_END}: {source}")
    existing = target.read_text(encoding="utf-8") if target.is_file() else ""
    if BLOCK_START in existing and BLOCK_END in existing:
        start = existing.index(BLOCK_START)
        end = existing.index(BLOCK_END, start) + len(BLOCK_END)
        tail = existing[end:]
        if tail.startswith("\n"):
            tail = tail[1:]
        merged = existing[:start] + block + tail
        if not merged.endswith("\n"):
            merged += "\n"
    elif existing.strip():
        merged = existing.rstrip("\n") + "\n\n" + block
    else:
        merged = block
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(merged, encoding="utf-8")
    return [str(target.relative_to(base).as_posix())]


def _apply_manifest_entry(base: Path, entry: dict[str, Any]) -> list[str]:
    """Install one manifest file entry (skill dir, single file or appended AGENTS block)."""
    source = _skill_source(entry["from"])
    target = safe_target(base, entry["to"])
    mode = entry.get("mode", "copy")
    if mode == "append":
        if not source.is_file():
            raise ValueError(f"append entry source must be a file: {entry['from']!r}")
        return _append_block(source, target, base)
    if source.is_dir():
        if target.exists() and not target.is_dir():
            raise ValueError(f"install target is a file, expected a directory: {entry['to']!r}")
        return [str(item.relative_to(base).as_posix()) for item in _copy_tree(source, target)]
    if target.exists() and target.is_dir():
        raise ValueError(f"install target is a directory, expected a file: {entry['to']!r}")
    _copy_tree(source, target)
    return [str(target.relative_to(base).as_posix())]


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
        skill_entries.append(
            {
                "from": entry["from"],
                "to": entry["to"],
                "target": str(target),
                "mode": entry.get("mode", "copy"),
            }
        )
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
    for entry in manifest["files"]:
        written.extend(_apply_manifest_entry(base, entry))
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
        written.extend(_apply_manifest_entry(base, entry))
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
        lines.append(
            "  PRO: license detected; run `pentool-mcp pro install` to install pentool-pro from the private release"
        )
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


PRO_REPO_DEFAULT = "DrXOps/pentool-pro"
PRO_VERSION_DEFAULT = "0.7.0"
PRO_RELEASE_API = "https://api.github.com/repos/{repo}/releases/tags/v{version}"


class ProInstallError(RuntimeError):
    """Raised when a PRO wheel install cannot proceed (license, token, release, checksum)."""


def pro_wheel_names(version: str, *, with_tui: bool = False) -> list[str]:
    names = [f"pentool_pro-{version}-py3-none-any.whl"]
    if with_tui:
        names.append(f"pentool_pro_tui-{version}-py3-none-any.whl")
    return names


def parse_sha256sums(text: str) -> dict[str, str]:
    sums: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            raise ProInstallError(f"malformed SHA256SUMS line: {line!r}")
        digest, name = parts[0].lower(), parts[1].strip().lstrip("*")
        if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            raise ProInstallError(f"malformed SHA256SUMS digest for {name!r}")
        sums[name] = digest
    return sums


def sha256_file(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _github_token() -> tuple[str | None, str | None]:
    """Return (env_name, value) from GITHUB_TOKEN or GH_TOKEN; never log the value."""
    for env_name in ("GITHUB_TOKEN", "GH_TOKEN"):
        value = os.environ.get(env_name, "").strip()
        if value:
            return env_name, value
    return None, None


def fetch_release_assets(repo: str, version: str, token: str) -> dict[str, str]:
    """Return {asset_name: api_asset_url} for release v{version}; errors never include the token."""
    import urllib.error
    import urllib.request

    url = PRO_RELEASE_API.format(repo=repo, version=version)
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "pentool-mcp",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise ProInstallError(
                f"GitHub token rejected (HTTP {exc.code}) — check GITHUB_TOKEN/GH_TOKEN has read access to {repo}"
            ) from None
        if exc.code == 404:
            raise ProInstallError(f"release v{version} not found in {repo} (check --version/--repo and token access)") from None
        raise ProInstallError(f"GitHub API error HTTP {exc.code} for {repo} v{version}") from None
    except urllib.error.URLError as exc:
        raise ProInstallError(f"cannot reach GitHub API: {exc.reason}") from None
    assets: dict[str, str] = {}
    for asset in payload.get("assets", []):
        name = asset.get("name")
        asset_url = asset.get("url")
        if isinstance(name, str) and isinstance(asset_url, str):
            assets[name] = asset_url
    return assets


def download_asset(url: str, token: str, dest: Path) -> Path:
    """Download one release asset (Bearer token in the header, never printed)."""
    import urllib.error
    import urllib.request

    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/octet-stream",
            "User-Agent": "pentool-mcp",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response, open(dest, "wb") as fh:
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                fh.write(chunk)
    except urllib.error.HTTPError as exc:
        raise ProInstallError(f"cannot download release asset (HTTP {exc.code})") from None
    except urllib.error.URLError as exc:
        raise ProInstallError(f"cannot download release asset: {exc.reason}") from None
    return dest


def verify_pro_wheels(paths: dict[str, Path], sums: dict[str, str] | None) -> None:
    """Verify every wheel against SHA256SUMS when the checksum file is present."""
    if not sums:
        return
    for name, path in paths.items():
        expected = sums.get(name)
        if expected is None:
            raise ProInstallError(f"{name} is not listed in SHA256SUMS; refusing to install")
        actual = sha256_file(path)
        if actual != expected:
            raise ProInstallError(f"SHA256 mismatch for {name}: expected {expected}, got {actual}")


def run_pip_install(wheel_paths: list[Path]) -> None:
    import subprocess

    cmd = [sys.executable, "-m", "pip", "install", "--no-deps", "--upgrade", *[str(p) for p in wheel_paths]]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        tail = (result.stderr or result.stdout or "").strip().splitlines()[-3:]
        raise ProInstallError(f"pip install failed (exit {result.returncode}): {' | '.join(tail)}")


def install_pro(
    *,
    key: str | None = None,
    version: str = PRO_VERSION_DEFAULT,
    repo: str = PRO_REPO_DEFAULT,
    from_dir: str | Path | None = None,
    with_tui: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Install pentool-pro (and optionally pentool-pro-tui) wheels after a licence check.

    Wheels come from the private GitHub Release of `repo` (token from GITHUB_TOKEN/GH_TOKEN)
    or from a local directory (--from-dir). The licence key and token are never logged.
    """
    license_ok = license_present()
    if not license_ok and not (key and str(key).strip()):
        raise ProInstallError(
            "license not found at ~/.pentool/license.dat; activate a license first "
            "(pentool license activate <KEY>) or pass --key. PRO tools stay disabled."
        )
    names = pro_wheel_names(version, with_tui=with_tui)
    plan: dict[str, Any] = {
        "package": f"pentool-pro {version}" + (f" + pentool-pro-tui {version}" if with_tui else ""),
        "version": version,
        "repo": repo,
        "with_tui": with_tui,
        "license": "license.dat" if license_ok else "--key",
        "wheels": names,
        "wheels_detail": [],
        "source": "github",
        "release": f"{repo} v{version}",
        "sha256sums": False,
        "token_env": None,
        "dry_run": dry_run,
        "installed": [],
        "install_command": [sys.executable, "-m", "pip", "install", "--no-deps", "--upgrade", *names],
    }
    if dry_run:
        if from_dir:
            directory = Path(from_dir).expanduser()
            plan["source"] = "dir"
            plan["release"] = str(directory)
            plan["wheels_detail"] = [str(directory / name) for name in names]
        return plan

    wheel_paths: dict[str, Path] = {}
    if from_dir:
        directory = Path(from_dir).expanduser().resolve()
        if not directory.is_dir():
            raise ProInstallError(f"--from-dir is not a directory: {directory}")
        plan["source"] = "dir"
        plan["release"] = str(directory)
        sums_path = directory / "SHA256SUMS"
        sums = parse_sha256sums(sums_path.read_text(encoding="utf-8")) if sums_path.is_file() else None
        plan["sha256sums"] = sums is not None
        missing = [name for name in names if not (directory / name).is_file()]
        if missing:
            raise ProInstallError(f"missing wheel(s) in {directory}: {', '.join(missing)}")
        for name in names:
            wheel_paths[name] = directory / name
        verify_pro_wheels(wheel_paths, sums)
    else:
        env_name, token = _github_token()
        if token is None:
            raise ProInstallError(
                f"GitHub token required to download PRO wheels from {repo}: set GITHUB_TOKEN or GH_TOKEN "
                f"(with read access to {repo}), or use --from-dir with downloaded wheels"
            )
        plan["token_env"] = env_name
        assets = fetch_release_assets(repo, version, token)
        missing = [name for name in names if name not in assets]
        if missing:
            raise ProInstallError(f"release v{version} in {repo} is missing asset(s): {', '.join(missing)}")
        import tempfile

        workdir = Path(tempfile.mkdtemp(prefix="pentool-pro-"))
        sums = None
        if "SHA256SUMS" in assets:
            sums_file = download_asset(assets["SHA256SUMS"], token, workdir / "SHA256SUMS")
            plan["sha256sums"] = True
            sums = parse_sha256sums(sums_file.read_text(encoding="utf-8"))
        for name in names:
            wheel_paths[name] = download_asset(assets[name], token, workdir / name)
        verify_pro_wheels(wheel_paths, sums)
    plan["wheels_detail"] = [str(path) for path in wheel_paths.values()]
    run_pip_install(list(wheel_paths.values()))
    plan["installed"] = list(names)
    return plan


def format_pro_plan(plan: dict[str, Any]) -> str:
    header = "pro install plan (dry-run):" if plan["dry_run"] else "pro installed:"
    lines = [header]
    lines.append(f"  package: {plan['package']}")
    lines.append(f"  source: {plan['source']} ({plan['release']})")
    lines.append(f"  license: {plan['license']}")
    if plan["source"] == "github":
        env_hint = plan.get("token_env") or "GITHUB_TOKEN/GH_TOKEN"
        lines.append(f"  token: {env_hint} (env, never logged)")
    lines.append(f"  wheels: {', '.join(plan['wheels'])}")
    if plan.get("sha256sums"):
        lines.append("  checksums: SHA256SUMS verified")
    elif plan["dry_run"]:
        lines.append("  checksums: SHA256SUMS when present")
    if plan["dry_run"]:
        lines.append(f"  install: {' '.join(str(part) for part in plan['install_command'])}")
    else:
        for name in plan.get("installed", []):
            lines.append(f"  installed: {name}")
    return "\n".join(lines)

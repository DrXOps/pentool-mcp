"""CLI, install, doctor and script tests for pentool-mcp (M7)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pentool_mcp import __version__, cli, install
from pentool_mcp.skills import (
    HARNESSES_DIR,
    REPO_ROOT,
    RESOURCES_DIR,
    ROOT_HARNESSES_DIR,
    ROOT_SKILLS_DIR,
    list_skills,
)


def _project_files(base: Path) -> tuple[Path, Path]:
    return base / ".claude" / "skills" / "pentool-scan" / "SKILL.md", base / ".mcp.json"


def test_version_and_help_surface(capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert f"pentool-mcp {__version__}" in capsys.readouterr().out

    help_text = cli._parser().format_help()
    for command in ("serve", "install", "update", "browser", "skills", "doctor", "pro"):
        assert command in help_text, f"missing CLI command in help: {command}"


def test_install_dry_run_prints_plan_without_writing(tmp_path, capsys, monkeypatch) -> None:
    monkeypatch.setattr(install, "license_present", lambda: False)
    rc = cli.main(["install", "--harness", "claude-code", "--dir", str(tmp_path), "--dry-run"])
    captured = capsys.readouterr()
    assert rc == 0, captured.err
    out = captured.out
    assert "install plan (dry-run):" in out
    assert "package: pentool-mcp" in out
    assert "skills: skills/pentool-scan -> .claude/skills/pentool-scan" in out
    assert "browser:" in out
    assert "PRO: skipped (no license)" in out
    skill_path, mcp_path = _project_files(tmp_path)
    assert not skill_path.exists()
    assert not mcp_path.exists()


def test_install_real_writes_skill_and_mcp_config(tmp_path, capsys, monkeypatch) -> None:
    monkeypatch.setattr(install, "license_present", lambda: False)
    rc = cli.main(["install", "--harness", "claude-code", "--dir", str(tmp_path)])
    captured = capsys.readouterr()
    assert rc == 0, captured.err

    skill_path, mcp_path = _project_files(tmp_path)
    assert skill_path.is_file(), f"SKILL.md was not installed: {skill_path}"
    text = skill_path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    assert "name: pentool-scan" in text
    assert "target_scope" in text and "scan_start" in text

    assert mcp_path.is_file(), ".mcp.json was not installed"
    data = json.loads(mcp_path.read_text(encoding="utf-8"))
    server = data["mcpServers"]["pentool"]
    assert server["command"] == "pentool-mcp"
    assert server["args"][:2] == ["serve", "--project"]
    assert server["args"][2].endswith("pentool.db")
    assert "--read-only" in server["args"]
    assert "--unsafe-any-host" not in server["args"]
    assert server["env"] == {"PENTOOL_LOG_LEVEL": "INFO"}
    assert "wrote:" in captured.out

    # Idempotent re-install.
    rc2 = cli.main(["install", "--harness", "claude-code", "--dir", str(tmp_path)])
    assert rc2 == 0
    assert skill_path.is_file() and mcp_path.is_file()


def test_install_auto_harness_resolves_claude_code(tmp_path, capsys, monkeypatch) -> None:
    monkeypatch.setattr(install, "license_present", lambda: False)
    rc = cli.main(["install", "--harness", "auto", "--dir", str(tmp_path), "--dry-run"])
    captured = capsys.readouterr()
    assert rc == 0, captured.err
    assert "harness: claude-code" in captured.out


def test_install_unknown_harness_refused(tmp_path, capsys) -> None:
    rc = cli.main(["install", "--harness", "no-such-harness", "--dir", str(tmp_path)])
    captured = capsys.readouterr()
    assert rc != 0
    assert "unknown harness" in captured.err
    skill_path, mcp_path = _project_files(tmp_path)
    assert not skill_path.exists() and not mcp_path.exists()


def test_safe_target_rejects_traversal_and_absolute_paths(tmp_path) -> None:
    with pytest.raises(ValueError):
        install.safe_target(tmp_path, "../escape")
    with pytest.raises(ValueError):
        install.safe_target(tmp_path, "/etc/passwd")
    with pytest.raises(ValueError):
        install.safe_target(tmp_path, "")
    target = install.safe_target(tmp_path, ".claude/skills/pentool-scan")
    assert tmp_path.resolve() in target.parents


def test_skills_install_dry_run_and_real(tmp_path, capsys, monkeypatch) -> None:
    monkeypatch.setattr(install, "license_present", lambda: False)
    rc = cli.main(["skills", "install", "--harness", "claude-code", "--dir", str(tmp_path), "--dry-run"])
    assert rc == 0
    skill_path, mcp_path = _project_files(tmp_path)
    assert not skill_path.exists() and not mcp_path.exists()

    rc = cli.main(["skills", "install", "--harness", "claude-code", "--dir", str(tmp_path)])
    assert rc == 0
    assert skill_path.is_file()
    assert not mcp_path.exists(), "skills install must not write the MCP config"
    assert "skills installed:" in capsys.readouterr().out


def test_build_mcp_config_modes_no_secrets(tmp_path) -> None:
    project_db = tmp_path / "pentool.db"
    native = install.build_mcp_config(mode="native", project_db=project_db, project_dir=tmp_path)
    server = native["mcpServers"]["pentool"]
    assert server["command"] == "pentool-mcp"
    assert server["args"] == ["serve", "--project", str(project_db), "--read-only"]
    assert server["env"] == {"PENTOOL_LOG_LEVEL": "INFO"}

    docker = install.build_mcp_config(
        mode="docker", project_db=project_db, project_dir=tmp_path, image="ghcr.io/drxops/pentool-mcp:1.0.4"
    )
    dserver = docker["mcpServers"]["pentool"]
    assert dserver["command"] == "docker"
    assert "-i" in dserver["args"] and "--rm" in dserver["args"]
    assert "-t" not in dserver["args"], "docker stdio transport must not allocate a TTY"
    assert f"{tmp_path.resolve().as_posix()}:/data" in dserver["args"]
    assert "ghcr.io/drxops/pentool-mcp:1.0.4" in dserver["args"]
    assert "--unsafe-any-host" not in dserver["args"]

    wsl = install.build_mcp_config(mode="wsl", project_db=project_db, project_dir=tmp_path)
    wserver = wsl["mcpServers"]["pentool"]
    assert wserver["command"] == "wsl.exe"
    assert wserver["args"][:3] == ["-e", "bash", "-lc"]
    assert "exec ~/.local/bin/pentool-mcp serve" in wserver["args"][3]
    assert "--read-only" in wserver["args"][3]
    assert "--unsafe-any-host" not in wserver["args"][3]


def test_doctor_output_and_exit_code(capsys) -> None:
    rc = cli.main(["doctor"])
    out = capsys.readouterr().out
    assert rc == 0, out
    for prefix in ("python:", "pentool-core:", "skills:", "harnesses:", "browser:", "license:"):
        assert f"  {prefix}" in out, f"doctor output missing {prefix}: {out!r}"


def test_pro_install_refuses_without_license_and_dry_runs_with_key(capsys, monkeypatch) -> None:
    monkeypatch.setattr(install, "license_present", lambda: False)
    rc = cli.main(["pro", "install"])
    captured = capsys.readouterr()
    assert rc != 0
    assert "license not found" in captured.err

    rc = cli.main(["pro", "install", "--key", "TESTKEY-FAKE", "--dry-run"])
    captured = capsys.readouterr()
    assert rc == 0
    assert "pro install plan (dry-run):" in captured.out
    assert "pentool-pro 0.7.0" in captured.out
    assert "pentool_pro-0.7.0-py3-none-any.whl" in captured.out
    assert "TESTKEY-FAKE" not in captured.out and "TESTKEY-FAKE" not in captured.err


def test_browser_status_and_install_stub(capsys, monkeypatch) -> None:
    # Keep the test deterministic on hosts where a real Lightpanda binary is
    # present on PATH/LIGHTPANDA_BIN: the stub branch reports the platform
    # message with both "Lightpanda" and "HTTP" wording.
    monkeypatch.setattr(install, "find_lightpanda_binary", lambda: None)
    monkeypatch.setattr(install, "platform_supported", lambda: False)
    rc = cli.main(["browser", "status"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "browser:" in out

    rc = cli.main(["browser", "install"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Lightpanda" in out
    assert "HTTP" in out


def test_update_and_skills_list(capsys) -> None:
    rc = cli.main(["update", "--dry-run"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "dry-run" in out
    assert "skills" in out

    rc = cli.main(["skills", "list"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "pentool-scan" in out


def test_root_mcp_json_snippet_is_safe() -> None:
    path = REPO_ROOT / ".mcp.json"
    assert path.is_file(), ".mcp.json snippet missing"
    text = path.read_text(encoding="utf-8")
    data = json.loads(text)
    server = data["mcpServers"]["pentool"]
    assert server["command"] == "pentool-mcp"
    assert server["args"] == ["serve", "--project", "/path/to/project.db"]
    assert server["env"] == {"PENTOOL_LOG_LEVEL": "INFO"}
    for marker in ("AKIA", "BEGIN PRIVATE KEY", "Bearer ", "password", "secret", "api_key"):
        assert marker.lower() not in text.lower(), f"secret-like marker in .mcp.json: {marker}"


def test_install_scripts_present_and_safe() -> None:
    sh = (REPO_ROOT / "scripts" / "install.sh").read_text(encoding="utf-8")
    ps1 = (REPO_ROOT / "scripts" / "install.ps1").read_text(encoding="utf-8")
    for script in (sh, ps1):
        assert "pentool-mcp" in script
        assert "PRO: skipped (no license)" in script
        assert "browser" in script
        assert "pentool-mcp install" in script
        for marker in ("AKIA", "BEGIN PRIVATE KEY", "Bearer ", "password=", "api_key"):
            assert marker not in script
    assert "--dry-run" in sh and "--yes" in sh
    assert "DryRun" in ps1 and "$Yes" in ps1


def test_packaged_skill_and_harness_resources_match_repo_assets() -> None:
    packaged_skills = RESOURCES_DIR / "skills"
    packaged_harnesses = RESOURCES_DIR / "harnesses"
    root_skill_files = {p.relative_to(ROOT_SKILLS_DIR): p for p in ROOT_SKILLS_DIR.rglob("*") if p.is_file()}
    packaged_skill_files = {p.relative_to(packaged_skills): p for p in packaged_skills.rglob("*") if p.is_file()}
    assert set(root_skill_files) == set(packaged_skill_files)
    for rel, path in root_skill_files.items():
        assert path.read_bytes() == packaged_skill_files[rel].read_bytes(), f"stale packaged skill: {rel}"

    root_manifests = {p.relative_to(ROOT_HARNESSES_DIR): p for p in ROOT_HARNESSES_DIR.rglob("*") if p.is_file()}
    packaged_manifests = {p.relative_to(packaged_harnesses): p for p in packaged_harnesses.rglob("*") if p.is_file()}
    assert set(root_manifests) == set(packaged_manifests)
    for rel, path in root_manifests.items():
        assert path.read_bytes() == packaged_manifests[rel].read_bytes(), f"stale packaged manifest: {rel}"

    assert list_skills(packaged_skills)
    assert HARNESSES_DIR.is_dir()


SKILL_NAMES = ["pentool-recon", "pentool-report", "pentool-proxy", "pentool-scan"]
HARNESS_EXPECTED = {
    "claude-code": {
        "mcp": ".mcp.json",
        "files": [f".claude/skills/{name}/SKILL.md" for name in SKILL_NAMES],
    },
    "cursor": {
        "mcp": ".cursor/mcp.json",
        "files": [f".cursor/rules/{name}.mdc" for name in SKILL_NAMES],
    },
    "codex": {"mcp": ".codex/mcp.json", "files": ["AGENTS.md"]},
    "dsh": {
        "mcp": ".mcp.json",
        "files": [f"pentool/skills/{name}/SKILL.md" for name in SKILL_NAMES],
    },
}


@pytest.mark.parametrize("harness", sorted(HARNESS_EXPECTED))
def test_install_each_harness_creates_expected_files(harness, tmp_path, capsys, monkeypatch) -> None:
    monkeypatch.setattr(install, "license_present", lambda: False)
    expected = HARNESS_EXPECTED[harness]
    agents = tmp_path / "AGENTS.md"
    if harness == "codex":
        agents.write_text("# Project notes\n\nKeep me.\n", encoding="utf-8")

    rc = cli.main(["install", "--harness", harness, "--dir", str(tmp_path), "--dry-run"])
    assert rc == 0, capsys.readouterr().err
    out = capsys.readouterr().out
    assert f"harness: {harness}" in out
    assert "skills:" in out
    assert not (tmp_path / expected["mcp"]).exists(), "dry-run must not write the MCP config"

    rc = cli.main(["install", "--harness", harness, "--dir", str(tmp_path)])
    assert rc == 0, capsys.readouterr().err
    for rel in expected["files"]:
        path = tmp_path / rel
        assert path.is_file(), f"{harness}: missing {rel}"
        text = path.read_text(encoding="utf-8")
        assert "--unsafe-any-host" not in text
        assert "BEGIN PRIVATE KEY" not in text and "AKIA" not in text

    mcp_path = tmp_path / expected["mcp"]
    data = json.loads(mcp_path.read_text(encoding="utf-8"))
    server = data["mcpServers"]["pentool"]
    assert server["command"] == "pentool-mcp"
    assert "--read-only" in server["args"]
    assert "--unsafe-any-host" not in server["args"]

    if harness == "codex":
        agents_text = agents.read_text(encoding="utf-8")
        assert "Keep me." in agents_text, "existing AGENTS.md content must be preserved"
        assert agents_text.count("<!-- pentool:start -->") == 1
        for name in SKILL_NAMES:
            assert name in agents_text
        rc2 = cli.main(["install", "--harness", "codex", "--dir", str(tmp_path)])
        assert rc2 == 0
        assert agents.read_text(encoding="utf-8") == agents_text, "re-install must replace the block, not duplicate it"
    if harness == "cursor":
        mdc = (tmp_path / ".cursor" / "rules" / "pentool-scan.mdc").read_text(encoding="utf-8")
        assert mdc.startswith("---\n") and "name: pentool-scan" in mdc
    if harness == "dsh":
        skill = (tmp_path / "pentool" / "skills" / "pentool-recon" / "SKILL.md").read_text(encoding="utf-8")
        assert "name: pentool-recon" in skill


@pytest.mark.parametrize(
    "harness, expected_file, mcp_config",
    [
        ("cursor", ".cursor/rules/pentool-scan.mdc", ".cursor/mcp.json"),
        ("dsh", "pentool/skills/pentool-scan/SKILL.md", ".mcp.json"),
    ],
)
def test_skills_install_for_new_harnesses_without_mcp_config(
    harness, expected_file, mcp_config, tmp_path, capsys, monkeypatch
) -> None:
    monkeypatch.setattr(install, "license_present", lambda: False)
    rc = cli.main(["skills", "install", "--harness", harness, "--dir", str(tmp_path)])
    assert rc == 0, capsys.readouterr().err
    assert (tmp_path / expected_file).is_file()
    assert not (tmp_path / mcp_config).exists(), "skills install must not write the MCP config"

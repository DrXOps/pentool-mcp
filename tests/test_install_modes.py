"""Install modes (native/wsl/docker) and install-script text tests (M7c)."""

from __future__ import annotations

import json
import sys

import pytest

from pentool_mcp import cli, install


def test_windows_to_wsl_path_conversion() -> None:
    assert (
        install._windows_path_to_wsl(r"C:\Users\you\projects\pentool\p.db") == "/mnt/c/Users/you/projects/pentool/p.db"
    )
    assert install._windows_path_to_wsl("D:/data/project.db") == "/mnt/d/data/project.db"
    assert install._windows_path_to_wsl("/home/you/project.db") == "/home/you/project.db"


def test_native_config_direct_pentool_mcp(tmp_path) -> None:
    db = tmp_path / "pentool.db"
    data = install.build_mcp_config(mode="native", project_db=db, project_dir=tmp_path)
    server = data["mcpServers"]["pentool"]
    assert server["command"] == "pentool-mcp"
    assert server["args"] == ["serve", "--project", str(db), "--read-only"]
    assert "--unsafe-any-host" not in server["args"]
    assert server["env"] == {"PENTOOL_LOG_LEVEL": "INFO"}


def test_wsl_config_uses_wsl_exe_and_linux_path(tmp_path) -> None:
    db = tmp_path / "pentool.db"
    data = install.build_mcp_config(mode="wsl", project_db=db, project_dir=tmp_path)
    server = data["mcpServers"]["pentool"]
    assert server["command"] == "wsl.exe"
    assert server["args"][:3] == ["-e", "bash", "-lc"]
    command = server["args"][3]
    assert command.startswith("exec ~/.local/bin/pentool-mcp serve --project ")
    assert "--read-only" in command
    assert "--unsafe-any-host" not in command
    if sys.platform.startswith("win"):
        assert "serve --project /mnt/" in command


def test_docker_config_uses_i_without_t_and_mounts_data_and_license(tmp_path) -> None:
    db = tmp_path / "pentool.db"
    data = install.build_mcp_config(
        mode="docker", project_db=db, project_dir=tmp_path, image="ghcr.io/drxops/pentool-mcp:1.0.6"
    )
    server = data["mcpServers"]["pentool"]
    args = server["args"]
    assert server["command"] == "docker"
    assert args[:3] == ["run", "-i", "--rm"]
    assert "-t" not in args, "stdio transport must not allocate a TTY"
    assert f"{tmp_path.resolve().as_posix()}:/data" in args
    license_mount = next(a for a in args if a.endswith(":/run/secrets/pentool-license:ro"))
    assert "license.dat" in license_mount
    assert "ghcr.io/drxops/pentool-mcp:1.0.6" in args
    assert args[-6:] == [
        "serve",
        "--project",
        "/data/pentool.db",
        "--read-only",
        "--export-dir",
        "/data/exports",
    ]
    assert "--unsafe-any-host" not in args
    text = json.dumps(data)
    for marker in ("AKIA", "BEGIN PRIVATE KEY", "Bearer ", "password"):
        assert marker not in text


@pytest.mark.parametrize("mode", ["native", "wsl", "docker"])
def test_cli_install_mode_dry_run_prints_command_without_writing(tmp_path, capsys, monkeypatch, mode) -> None:
    monkeypatch.setattr(install, "license_present", lambda: False)
    target = tmp_path / f"target-{mode}"
    rc = cli.main(["install", "--harness", "claude-code", "--dir", str(target), "--mode", mode, "--dry-run"])
    captured = capsys.readouterr()
    assert rc == 0, captured.err
    out = captured.out
    assert "mcp server:" in out
    assert "mcp config: .mcp.json" in out
    if mode == "native":
        assert "mcp server: pentool-mcp serve --project" in out
        assert "--read-only" in out
    elif mode == "wsl":
        assert "mcp server: wsl.exe -e bash -lc" in out
        assert "exec ~/.local/bin/pentool-mcp serve --project" in out
        assert "--read-only" in out
    else:
        assert "mcp server: docker run -i --rm" in out
        assert "-t " not in out
        assert "/data/pentool.db" in out
        assert "/run/secrets/pentool-license:ro" in out
    assert "--unsafe-any-host" not in out
    assert not target.exists(), "dry-run must not create the target directory"


def test_install_ps1_has_wsl_detection_and_conversion_text() -> None:
    script = (install.REPO_ROOT / "scripts" / "install.ps1").read_text(encoding="utf-8")
    for marker in (
        "Convert-ToWslPath",
        "/mnt/",
        "wsl.exe",
        "-e",
        "bash",
        "-lc",
        "exec ~/.local/bin/pentool-mcp serve",
        "--project",
        "--read-only",
        "DryRun",
        'ValidateSet("native", "wsl", "docker")',
        "PRO: skipped (no license)",
    ):
        assert marker in script, f"install.ps1 missing {marker!r}"
    assert "docker run -i --rm" in script
    assert "-t " not in script
    for marker in ("AKIA", "BEGIN PRIVATE KEY", "Bearer ", "password="):
        assert marker not in script


def test_install_sh_supports_three_modes() -> None:
    script = (install.REPO_ROOT / "scripts" / "install.sh").read_text(encoding="utf-8")
    assert "native|wsl|docker" in script
    assert "--dry-run" in script
    assert "PRO: skipped (no license)" in script
    for marker in ("AKIA", "BEGIN PRIVATE KEY", "Bearer ", "password="):
        assert marker not in script

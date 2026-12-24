"""PRO install tests: licence gate, GitHub Release download, SHA256SUMS, --from-dir, --with-tui."""

from __future__ import annotations

import hashlib
import io
import json
import tempfile
import urllib.error
import urllib.request

import pytest

from pentool_mcp import cli, install

SECRET_KEY = "TESTKEY-FAKE-0123456789"
SECRET_TOKEN = "ghp_fake_token_0123456789abcdef"


def _wheel_bytes(tag: str) -> bytes:
    return f"fake wheel payload {tag}".encode("utf-8")


def _sums_line(data: bytes, name: str) -> str:
    return f"{hashlib.sha256(data).hexdigest()}  {name}"


def _write_local_release(directory, *, with_tui: bool = False, version: str = "0.7.0", sums: bool = True):
    directory.mkdir(parents=True, exist_ok=True)
    names = install.pro_wheel_names(version, with_tui=with_tui)
    lines = []
    for name in names:
        data = _wheel_bytes(name)
        (directory / name).write_bytes(data)
        lines.append(_sums_line(data, name))
    if sums:
        (directory / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return names


def _patch_mkdtemp(monkeypatch, tmp_path) -> None:
    """Point tempfile.mkdtemp at a tmp_path subdirectory (works under any sandbox)."""
    work = tmp_path / "pro-work"

    def fake_mkdtemp(prefix: str = "") -> str:
        work.mkdir(parents=True, exist_ok=True)
        return str(work)

    monkeypatch.setattr(tempfile, "mkdtemp", fake_mkdtemp)


def _fake_github(monkeypatch, tmp_path, *, with_tui: bool = False, version: str = "0.7.0"):
    """Patch fetch_release_assets + download_asset + run_pip_install with an in-memory release."""
    _patch_mkdtemp(monkeypatch, tmp_path)
    names = install.pro_wheel_names(version, with_tui=with_tui)
    payloads = {name: _wheel_bytes(name) for name in names}
    payloads["SHA256SUMS"] = ("\n".join(_sums_line(data, name) for name, data in payloads.items()) + "\n").encode()
    assets = {name: f"https://api.github.com/fake/assets/{name}" for name in payloads}
    downloaded: list[str] = []
    pip_calls: list[list] = []

    def fake_fetch(repo: str, ver: str, token: str) -> dict[str, str]:
        assert token == SECRET_TOKEN
        return dict(assets)

    def fake_download(url: str, token: str, dest):
        assert token == SECRET_TOKEN
        name = url.rsplit("/", 1)[-1]
        dest.write_bytes(payloads[name])
        downloaded.append(name)
        return dest

    def fake_pip(wheel_paths):
        pip_calls.append(list(wheel_paths))

    monkeypatch.setattr(install, "fetch_release_assets", fake_fetch)
    monkeypatch.setattr(install, "download_asset", fake_download)
    monkeypatch.setattr(install, "run_pip_install", fake_pip)
    return {"assets": assets, "downloaded": downloaded, "pip_calls": pip_calls}


def test_pro_install_refuses_without_license_or_key(capsys, monkeypatch) -> None:
    monkeypatch.setattr(install, "license_present", lambda: False)
    with pytest.raises(install.ProInstallError) as excinfo:
        install.install_pro()
    assert "license not found" in str(excinfo.value)

    rc = cli.main(["pro", "install"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "license not found" in captured.err


def test_pro_install_dry_run_with_key_prints_plan_without_network(capsys, monkeypatch) -> None:
    monkeypatch.setattr(install, "license_present", lambda: False)

    def fail_fetch(*args, **kwargs):
        raise AssertionError("dry-run must not call GitHub API")

    monkeypatch.setattr(install, "fetch_release_assets", fail_fetch)
    monkeypatch.setattr(install, "run_pip_install", fail_fetch)
    rc = cli.main(["pro", "install", "--key", SECRET_KEY, "--dry-run", "--with-tui"])
    captured = capsys.readouterr()
    assert rc == 0
    assert "pro install plan (dry-run):" in captured.out
    assert "pentool-pro 0.7.0 + pentool-pro-tui 0.7.0" in captured.out
    assert "pentool_pro-0.7.0-py3-none-any.whl" in captured.out
    assert "pentool_pro_tui-0.7.0-py3-none-any.whl" in captured.out
    assert "github" in captured.out and "DrXOps/pentool-pro" in captured.out
    assert SECRET_KEY not in captured.out and SECRET_KEY not in captured.err


def test_pro_install_missing_token_is_a_clear_error(capsys, monkeypatch) -> None:
    monkeypatch.setattr(install, "license_present", lambda: True)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    with pytest.raises(install.ProInstallError) as excinfo:
        install.install_pro()
    assert "GITHUB_TOKEN" in str(excinfo.value) and "GH_TOKEN" in str(excinfo.value)

    rc = cli.main(["pro", "install"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "GitHub token required" in captured.err


def test_pro_install_github_flow_downloads_verifies_and_installs(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(install, "license_present", lambda: True)
    monkeypatch.setenv("GITHUB_TOKEN", SECRET_TOKEN)
    fake = _fake_github(monkeypatch, tmp_path)
    plan = install.install_pro()
    assert plan["source"] == "github"
    assert plan["token_env"] == "GITHUB_TOKEN"
    assert plan["license"] == "license.dat"
    assert plan["sha256sums"] is True
    assert plan["installed"] == ["pentool_pro-0.7.0-py3-none-any.whl"]
    assert fake["downloaded"] == ["SHA256SUMS", "pentool_pro-0.7.0-py3-none-any.whl"]
    assert len(fake["pip_calls"]) == 1 and len(fake["pip_calls"][0]) == 1
    assert fake["pip_calls"][0][0].name == "pentool_pro-0.7.0-py3-none-any.whl"
    text = install.format_pro_plan(plan)
    assert "pro installed:" in text and "installed: pentool_pro-0.7.0-py3-none-any.whl" in text
    assert SECRET_TOKEN not in text


def test_pro_install_with_tui_downloads_both_wheels(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(install, "license_present", lambda: True)
    monkeypatch.setenv("GH_TOKEN", SECRET_TOKEN)
    fake = _fake_github(monkeypatch, tmp_path, with_tui=True)
    plan = install.install_pro(with_tui=True)
    assert plan["token_env"] == "GH_TOKEN"
    assert plan["installed"] == [
        "pentool_pro-0.7.0-py3-none-any.whl",
        "pentool_pro_tui-0.7.0-py3-none-any.whl",
    ]
    assert fake["downloaded"] == [
        "SHA256SUMS",
        "pentool_pro-0.7.0-py3-none-any.whl",
        "pentool_pro_tui-0.7.0-py3-none-any.whl",
    ]
    assert len(fake["pip_calls"][0]) == 2


def test_pro_install_sha256_mismatch_refuses_to_install(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(install, "license_present", lambda: True)
    monkeypatch.setenv("GITHUB_TOKEN", SECRET_TOKEN)
    fake = _fake_github(monkeypatch, tmp_path)
    original_download = install.download_asset
    good_wheel = _wheel_bytes("pentool_pro-0.7.0-py3-none-any.whl")
    good_sums = (_sums_line(good_wheel, "pentool_pro-0.7.0-py3-none-any.whl") + "\n").encode("utf-8")

    def tampered(url, token, dest):
        dest.write_bytes(good_sums if url.endswith("SHA256SUMS") else b"tampered payload")
        return dest

    monkeypatch.setattr(install, "download_asset", tampered)
    monkeypatch.setattr(install, "run_pip_install", fake["pip_calls"].append)
    with pytest.raises(install.ProInstallError) as excinfo:
        install.install_pro()
    assert "SHA256 mismatch" in str(excinfo.value)
    assert fake["pip_calls"] == []
    assert original_download is not tampered


def test_pro_install_asset_not_in_checksums_is_rejected(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(install, "license_present", lambda: True)
    monkeypatch.setenv("GITHUB_TOKEN", SECRET_TOKEN)
    _patch_mkdtemp(monkeypatch, tmp_path)
    monkeypatch.setattr(
        install,
        "fetch_release_assets",
        lambda repo, version, token: {
            "pentool_pro-0.7.0-py3-none-any.whl": "https://api.github.com/fake/assets/pro",
            "SHA256SUMS": "https://api.github.com/fake/assets/sums",
        },
    )
    payloads = {
        "pro": _wheel_bytes("pro"),
        "sums": (f"{'0' * 64}  other.whl\n").encode("utf-8"),
    }

    def fake_download(url, token, dest):
        key = "pro" if url.endswith("/pro") else "sums"
        dest.write_bytes(payloads[key])
        return dest

    monkeypatch.setattr(install, "download_asset", fake_download)
    monkeypatch.setattr(install, "run_pip_install", lambda paths: None)
    with pytest.raises(install.ProInstallError) as excinfo:
        install.install_pro()
    assert "not listed in SHA256SUMS" in str(excinfo.value)


def test_pro_install_http_errors_have_clear_messages(monkeypatch) -> None:
    class FakeHTTPError(urllib.error.HTTPError):
        def __init__(self, code: int):
            super().__init__("https://api.github.com/x", code, "err", {}, io.BytesIO(b""))

    for code, needle in ((401, "GitHub token rejected"), (403, "GitHub token rejected"), (404, "not found")):
        def fake_urlopen(request, timeout=60, _code=code):
            raise FakeHTTPError(_code)

        monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
        with pytest.raises(install.ProInstallError) as excinfo:
            install.fetch_release_assets("DrXOps/pentool-pro", "0.7.0", SECRET_TOKEN)
        assert needle in str(excinfo.value)
        assert SECRET_TOKEN not in str(excinfo.value)


def test_fetch_release_assets_sends_bearer_header_not_token_in_url(monkeypatch) -> None:
    captured: dict[str, str] = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return json.dumps(
                {"assets": [{"name": "pentool_pro-0.7.0-py3-none-any.whl", "url": "https://api.github.com/a/1"}]}
            ).encode("utf-8")

    def fake_urlopen(request, timeout=60):
        captured["url"] = request.full_url
        captured["auth"] = request.get_header("Authorization")
        return FakeResponse()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    assets = install.fetch_release_assets("DrXOps/pentool-pro", "0.7.0", SECRET_TOKEN)
    assert assets == {"pentool_pro-0.7.0-py3-none-any.whl": "https://api.github.com/a/1"}
    assert captured["auth"] == f"Bearer {SECRET_TOKEN}"
    assert SECRET_TOKEN not in captured["url"]
    assert captured["url"] == "https://api.github.com/repos/DrXOps/pentool-pro/releases/tags/v0.7.0"


def test_pro_install_from_dir_offline(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(install, "license_present", lambda: True)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    names = _write_local_release(tmp_path / "wheels", with_tui=True)
    pip_calls: list[list] = []
    monkeypatch.setattr(install, "run_pip_install", lambda paths: pip_calls.append(list(paths)))
    plan = install.install_pro(from_dir=tmp_path / "wheels", with_tui=True)
    assert plan["source"] == "dir"
    assert plan["sha256sums"] is True
    assert plan["installed"] == names
    assert [p.name for p in pip_calls[0]] == names
    assert all(p.parent == (tmp_path / "wheels").resolve() for p in pip_calls[0])


def test_pro_install_from_dir_dry_run_and_missing_wheel(monkeypatch, tmp_path, capsys) -> None:
    monkeypatch.setattr(install, "license_present", lambda: True)
    _write_local_release(tmp_path / "wheels")
    monkeypatch.setattr(install, "run_pip_install", lambda paths: (_ for _ in ()).throw(AssertionError("dry-run")))
    rc = cli.main(["pro", "install", "--from-dir", str(tmp_path / "wheels"), "--dry-run"])
    captured = capsys.readouterr()
    assert rc == 0
    assert "source: dir" in captured.out
    assert "pentool_pro-0.7.0-py3-none-any.whl" in captured.out

    with pytest.raises(install.ProInstallError) as excinfo:
        install.install_pro(from_dir=tmp_path / "wheels", with_tui=True)
    assert "missing wheel(s)" in str(excinfo.value)

    with pytest.raises(install.ProInstallError) as excinfo2:
        install.install_pro(from_dir=tmp_path / "no-such-dir")
    assert "not a directory" in str(excinfo2.value)


def test_pro_install_from_dir_without_checksums_still_installs(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(install, "license_present", lambda: True)
    _write_local_release(tmp_path / "wheels", sums=False)
    monkeypatch.setattr(install, "run_pip_install", lambda paths: None)
    plan = install.install_pro(from_dir=tmp_path / "wheels")
    assert plan["sha256sums"] is False
    assert plan["installed"] == ["pentool_pro-0.7.0-py3-none-any.whl"]


def test_parse_sha256sums_accepts_binary_star_and_rejects_malformed() -> None:
    digest = hashlib.sha256(b"x").hexdigest()
    parsed = install.parse_sha256sums(f"{digest}  a.whl\n{digest} *b.whl\n")
    assert parsed == {"a.whl": digest, "b.whl": digest}
    with pytest.raises(install.ProInstallError):
        install.parse_sha256sums("not-a-digest  a.whl\n")
    with pytest.raises(install.ProInstallError):
        install.parse_sha256sums("onlyonefield\n")

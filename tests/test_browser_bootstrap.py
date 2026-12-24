"""Browser bootstrap/status policy tests for pentool-mcp (M8)."""

from __future__ import annotations

import sys

from pentool.utils import lightpanda as core_lightpanda

from pentool_mcp import cli, install


def test_status_non_linux_reports_unavailable_platform(monkeypatch) -> None:
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(install, "find_lightpanda_binary", lambda: None)
    assert install.browser_status_line() == "browser: unavailable (platform)"


def test_status_linux_distinguishes_missing_and_present(monkeypatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(install, "find_lightpanda_binary", lambda: None)
    assert install.browser_status_line() == "browser: unavailable (not installed; plain HTTP fallback)"
    monkeypatch.setattr(install, "find_lightpanda_binary", lambda: "/usr/local/bin/lightpanda")
    assert install.browser_status_line() == "browser: present (/usr/local/bin/lightpanda)"


def test_find_binary_delegates_to_core(monkeypatch) -> None:
    monkeypatch.setattr(core_lightpanda, "find_lightpanda_binary", lambda: "/core/lightpanda")
    assert install.find_lightpanda_binary() == "/core/lightpanda"


def test_browser_install_non_linux_never_downloads(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(install, "find_lightpanda_binary", lambda: None)
    monkeypatch.setattr(
        core_lightpanda,
        "ensure_lightpanda_with_consent",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("must not call download helper on Windows")),
    )
    rc = cli.main(["browser", "install", "--yes"])
    captured = capsys.readouterr()
    assert rc == 0
    assert "unavailable (platform)" in captured.out
    assert "Linux/WSL" in captured.out
    assert "plain HTTP" in captured.out
    assert "https://" not in captured.out


def test_browser_install_linux_delegates_to_core_consent(monkeypatch, capsys) -> None:
    calls: list[bool] = []
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(install, "find_lightpanda_binary", lambda: None)
    monkeypatch.setattr(install, "_core_lightpanda", lambda: core_lightpanda)
    monkeypatch.setattr(core_lightpanda, "platform_supported", lambda: True)

    def fake_ensure(auto_yes: bool = False) -> bool:
        calls.append(auto_yes)
        return True

    monkeypatch.setattr(core_lightpanda, "ensure_lightpanda_with_consent", fake_ensure)
    rc = cli.main(["browser", "install", "--yes"])
    captured = capsys.readouterr()
    assert rc == 0
    assert calls == [True]
    assert "installed" in captured.out
    assert "browser: installed" in captured.out


def test_browser_install_linux_declined_reports_http_fallback(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(install, "find_lightpanda_binary", lambda: None)
    monkeypatch.setattr(install, "_core_lightpanda", lambda: core_lightpanda)
    monkeypatch.setattr(core_lightpanda, "platform_supported", lambda: True)
    monkeypatch.setattr(core_lightpanda, "ensure_lightpanda_with_consent", lambda auto_yes=False: False)
    rc = cli.main(["browser", "install"])
    captured = capsys.readouterr()
    assert rc == 0
    assert "plain HTTP" in captured.out
    assert "not installed" in captured.out

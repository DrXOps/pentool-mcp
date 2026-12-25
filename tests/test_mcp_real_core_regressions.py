"""Regression tests for real pentool-core 0.7.1/0.7.2 integration reported by the owner.

- scan_start must construct the real ScanConfig without the removed ``use_ai`` kwarg;
- successful spider_status / license_status responses must not become MCP errors just
  because a dict carried ``error: None`` (server checks truthy errors only);
- no MCP source may reference removed AI kwargs/imports after the LLM-assistant cut.
"""

from __future__ import annotations

import asyncio
import inspect
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from pentool_mcp import server, tools
from pentool_mcp.handlers import scanner_tools, spider_tools
from pentool_mcp.runtime import Runtime, RuntimeConfig

_SRC = Path(__file__).resolve().parents[1] / "src" / "pentool_mcp"


def _free_license(monkeypatch):
    info = SimpleNamespace(valid=False, plan="free", features=[], expires=None, error="")
    monkeypatch.setattr("pentool.core.license.get_session_license", lambda: info)
    return info


def _runtime(monkeypatch) -> Runtime:
    monkeypatch.setattr(Runtime, "_load_cfg", staticmethod(lambda: None))
    return Runtime(RuntimeConfig(read_only=True))


def test_scan_start_uses_real_scanconfig_without_use_ai(monkeypatch):
    import pentool.services.scan_service as svc_mod

    real_scan_config = svc_mod.ScanConfig
    assert "use_ai" not in inspect.signature(real_scan_config.__init__).parameters

    seen: dict[str, object] = {}

    class FakeScanService:
        def __init__(self, **kwargs):
            seen["init"] = kwargs

        async def run(self, cfg):
            seen["cfg"] = cfg
            return []

    monkeypatch.setattr(svc_mod, "ScanService", FakeScanService)

    class FakeRT:
        db_path = ""

        def api(self, kind):
            return SimpleNamespace()

        def submit_job(self, kind, fn):
            asyncio.run(fn())
            return {"id": "scan-1", "kind": kind}

    res = scanner_tools._scan_start({"target": "https://example.com", "max_pages": 10}, FakeRT())
    assert res == {"id": "scan-1", "kind": "scan"}
    cfg = seen.get("cfg")
    assert isinstance(cfg, real_scan_config)
    assert cfg.targets == ["https://example.com"]
    assert cfg.max_pages == 10
    assert not hasattr(cfg, "use_ai")


def test_scan_start_schema_has_no_removed_use_ai():
    scan_tool = next(t for t in tools.TOOLS if t["name"] == "scan_start")
    props = scan_tool["inputSchema"]["properties"]
    assert "use_ai" not in props
    assert "use_ai" not in scan_tool["inputSchema"].get("required", [])


def test_mcp_source_has_no_removed_ai_kwargs_or_imports():
    forbidden = (
        "use_ai",
        "on_ai_action",
        "services.ai",
        "ai_worker",
        "AIWorker",
        "ensure_backend",
        "suggest_endpoints",
        "ai_host",
        "ai_port",
        "ai_model_path",
        "ai_auto_start",
        "ai_enabled",
        "ai_backend",
    )
    bad: list[str] = []
    for path in _SRC.rglob("*.py"):
        if "docs_data" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        for token in forbidden:
            if token in text:
                bad.append(f"{path.relative_to(_SRC)}: {token}")
    assert bad == []


def test_spider_status_success_is_not_iserror_and_has_no_error_none(monkeypatch):
    _free_license(monkeypatch)
    rt = _runtime(monkeypatch)
    monkeypatch.setattr(
        rt,
        "job_view",
        lambda jid: {"id": "spider-1", "kind": "spider", "state": "done", "error": None, "result": {"pages": 2}},
    )
    monkeypatch.setattr(spider_tools, "_LAST", {"id": "spider-1"})

    resp = server._handle(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "spider_status", "arguments": {}}},
        rt,
    )
    assert resp is not None and "error" not in resp
    result = resp["result"]
    assert result["isError"] is False
    text = result["content"][0]["text"]
    assert "Error: None" not in text
    payload = json.loads(text)
    assert payload["state"] == "done"
    assert "error" not in payload


def test_spider_status_real_error_still_iserror(monkeypatch):
    _free_license(monkeypatch)
    rt = _runtime(monkeypatch)
    monkeypatch.setattr(
        rt,
        "job_view",
        lambda jid: {"id": "spider-1", "kind": "spider", "state": "error", "error": "boom", "result": None},
    )
    monkeypatch.setattr(spider_tools, "_LAST", {"id": "spider-1"})

    resp = server._handle(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "spider_status", "arguments": {}}},
        rt,
    )
    assert resp is not None
    assert resp["result"]["isError"] is True
    assert "boom" in resp["result"]["content"][0]["text"]


def test_license_status_success_is_not_iserror_and_has_no_error_none(monkeypatch):
    _free_license(monkeypatch)
    rt = _runtime(monkeypatch)

    resp = server._handle(
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "license_status", "arguments": {}}},
        rt,
    )
    assert resp is not None and "error" not in resp
    result = resp["result"]
    assert result["isError"] is False
    text = result["content"][0]["text"]
    assert "Error: None" not in text
    assert "license_unavailable" not in text
    payload = json.loads(text)
    assert payload["plan"] == "free"
    assert "error" not in payload


def test_license_status_real_error_is_kept(monkeypatch):
    info = SimpleNamespace(valid=False, plan="free", features=[], expires=None, error="expired key")
    monkeypatch.setattr("pentool.core.license.get_session_license", lambda: info)
    rt = _runtime(monkeypatch)

    resp = server._handle(
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "license_status", "arguments": {}}},
        rt,
    )
    assert resp is not None
    result = resp["result"]
    assert result["isError"] is True
    assert "expired key" in result["content"][0]["text"]


@pytest.mark.parametrize("tool_name", ["spider_status", "intruder_status"])
def test_status_handlers_strip_error_none(monkeypatch, tool_name):
    _free_license(monkeypatch)
    rt = _runtime(monkeypatch)
    monkeypatch.setattr(
        rt,
        "job_view",
        lambda jid: {"id": "job-1", "kind": "job", "state": "done", "error": None, "result": {"ok": True}},
    )
    if tool_name == "spider_status":
        monkeypatch.setattr(spider_tools, "_LAST", {"id": "job-1"})
        out = spider_tools._spider_status({}, rt)
    else:
        from pentool_mcp.handlers import intruder_tools

        monkeypatch.setattr(intruder_tools, "_LAST", {"id": "job-1"})
        monkeypatch.setattr(rt, "api", lambda kind: SimpleNamespace(get_progress=lambda: (1, 2), is_running=False))
        out = intruder_tools._intruder_status({}, rt)
    assert out["state"] == "done"
    assert "error" not in out

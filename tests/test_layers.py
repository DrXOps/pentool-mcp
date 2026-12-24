"""Layer guard for pentool-mcp (moved from pentool/tools/check_layers.py, M5).

pentool_mcp may import pentool api/services/core/utils only: not modules,
storage, core.db_schema, tui or cli, and any pentool.services.* import must be
on the MCP allowlist (public façade entry points).
"""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "pentool_mcp"

FORBIDDEN = (
    "pentool.modules",
    "pentool.storage",
    "pentool.core.db_schema",
    "pentool.tui",
    "pentool.cli",
    "pentool.mcp",
)

ALLOWED_SERVICES: tuple[str, ...] = (
    "pentool.services.ai",
    "pentool.services.ai_endpoints",
    "pentool.services.ai_ranking",
    "pentool.services.custom_header",
    "pentool.services.host_limit",
    "pentool.services.project_settings",
    "pentool.services.proxy_service",
    "pentool.services.repeater_service",
    "pentool.services.scan_service",
    "pentool.services.oast",
    "pentool.services.tech_detector",
)


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
    return found


def _violations(imports: list[str]) -> list[str]:
    bad: list[str] = []
    for imp in imports:
        if any(imp == prefix or imp.startswith(prefix + ".") for prefix in FORBIDDEN):
            bad.append(f"forbidden import '{imp}' (violates MCP layer rule)")
            continue
        if imp == "pentool.services" or imp.startswith("pentool.services."):
            if not any(imp == allowed or imp.startswith(allowed + ".") for allowed in ALLOWED_SERVICES):
                bad.append(f"service '{imp}' is not in the MCP allowlist (add a façade method)")
    return bad


def test_no_mcp_layer_violations() -> None:
    violations: list[str] = []
    files = sorted(SRC.rglob("*.py"))
    assert files, f"no pentool_mcp sources found under {SRC}"
    for path in files:
        if "__pycache__" in path.parts:
            continue
        for violation in _violations(_imports(path)):
            violations.append(f"{path.relative_to(SRC.parent)}: {violation}")
    assert violations == [], "MCP layer rule violations:\n" + "\n".join(violations)


def test_rule_catches_forbidden_and_disallowed_service_imports() -> None:
    bad = _violations(
        [
            "pentool.modules.scanner",
            "pentool.storage.http_storage",
            "pentool.core.db_schema",
            "pentool.tui.app",
            "pentool.cli.main",
            "pentool.mcp.tools",
            "pentool.services.base_service",
        ]
    )
    assert len(bad) == 7, bad
    assert _violations(
        [
            "pentool.api.proxy_api",
            "pentool.core.license",
            "pentool.utils.parser",
            "pentool.services.proxy_service",
        ]
    ) == []

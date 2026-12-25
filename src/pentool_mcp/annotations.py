"""MCP ToolAnnotations for every pentool-mcp tool.

All four boolean hints required by the MCP ToolAnnotations schema are set
explicitly for all 47 tools:

- read-only tools: readOnlyHint=true, destructiveHint=false, idempotentHint=true;
- active tools (ACTIVE_TOOL_NAMES, require --allow-active + licence/scope guard):
  readOnlyHint=false, destructiveHint=true (hosts must warn), openWorldHint=true;
- openWorldHint=true for tools touching the target network, project DB, proxy,
  scanner, repeater, spider or OAST; false for local computation/docs/decoder/
  comparer/config/plugins/licence/heuristics/payload-catalogue tools.
"""

from __future__ import annotations

# Read-only tools that touch the project DB, proxy/scanner/spider state or target data.
_READ_ONLY_OPEN_WORLD: frozenset[str] = frozenset(
    {
        "scan_status",
        "findings_list",
        "proxy_history",
        "project_info",
        "intruder_status",
        "intruder_results",
        "proxy_status",
        "proxy_intercept_list",
        "proxy_request_get",
        "repeater_history",
        "repeater_tabs",
        "scan_stats",
        "spider_status",
        "target_tree",
        "target_node",
        "target_scope",
    }
)

# Pure local read-only tools: docs, decoders, comparer, sequencer analysis, config,
# plugins, licence status, scanner heuristics and the local payload catalogue.
_READ_ONLY_LOCAL: frozenset[str] = frozenset(
    {
        "docs_list",
        "docs_search",
        "docs_read",
        "decoder_operations",
        "decoder_op",
        "decoder_chain",
        "decoder_smart",
        "comparer_diff",
        "sequencer_analyze",
        "license_status",
        "scanner_heuristics",
        "config_get",
        "plugins_list",
        "intruder_payloads",
    }
)

# State-changing / network-active tools (must match ACTIVE_TOOL_NAMES).
_ACTIVE: frozenset[str] = frozenset(
    {
        "scan_start",
        "scan_stop",
        "scan_report",
        "proxy_start",
        "proxy_stop",
        "proxy_intercept_forward",
        "proxy_intercept_drop",
        "proxy_intercept_set",
        "proxy_match_replace",
        "spider_crawl",
        "spider_stop",
        "repeater_send",
        "intruder_start",
        "intruder_control",
        "intruder_export",
        "oast_token",
        "oast_interactions",
    }
)

# Stop/control operations that are safe to repeat (stopping an already stopped job).
_ACTIVE_IDEMPOTENT: frozenset[str] = frozenset({"scan_stop", "proxy_stop", "spider_stop"})


def _annotations(read_only: bool, destructive: bool, idempotent: bool, open_world: bool) -> dict[str, bool]:
    return {
        "readOnlyHint": read_only,
        "destructiveHint": destructive,
        "idempotentHint": idempotent,
        "openWorldHint": open_world,
    }


TOOL_ANNOTATIONS: dict[str, dict[str, bool]] = {
    **{name: _annotations(True, False, True, True) for name in _READ_ONLY_OPEN_WORLD},
    **{name: _annotations(True, False, True, False) for name in _READ_ONLY_LOCAL},
    **{
        name: _annotations(False, True, name in _ACTIVE_IDEMPOTENT, True)
        for name in _ACTIVE
    },
}

if len(TOOL_ANNOTATIONS) != 47:  # pragma: no cover - import-time contract check
    raise RuntimeError(f"expected annotations for 47 tools, got {len(TOOL_ANNOTATIONS)}")


def annotations_for(name: str) -> dict[str, bool]:
    """Return a fresh copy of the annotations for *name*."""
    try:
        return dict(TOOL_ANNOTATIONS[name])
    except KeyError:  # pragma: no cover - guarded by tests + import-time check
        raise RuntimeError(f"missing MCP tool annotations for {name!r}") from None

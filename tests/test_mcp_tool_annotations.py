"""Every MCP tool declares accurate ToolAnnotations (readOnly/destructive/idempotent/openWorld)."""

from __future__ import annotations

from pentool_mcp import annotations, tools

_BOOL_KEYS = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")


def test_all_tools_have_boolean_annotations():
    assert len(tools.TOOLS) == 47
    names = set()
    for tool in tools.TOOLS:
        name = tool["name"]
        names.add(name)
        ann = tool.get("annotations")
        assert isinstance(ann, dict), f"{name}: missing annotations"
        for key in _BOOL_KEYS:
            assert isinstance(ann.get(key), bool), f"{name}: {key} must be bool"
    assert names == set(annotations.TOOL_ANNOTATIONS)
    assert len(names) == 47


def test_annotations_map_matches_tool_list():
    by_name = {tool["name"]: tool["annotations"] for tool in tools.TOOLS}
    for name, ann in annotations.TOOL_ANNOTATIONS.items():
        assert by_name[name] == ann
    # Each descriptor gets its own copy (mutating one must not leak).
    assert tools.TOOLS[0]["annotations"] is not annotations.TOOL_ANNOTATIONS[tools.TOOLS[0]["name"]]


def test_read_only_tools_are_marked_read_only_and_non_destructive():
    read_only = {tool["name"] for tool in tools.TOOLS if not tool["annotations"]["destructiveHint"]}
    assert read_only == set(tools.READ_ONLY_TOOLS)
    for tool in tools.TOOLS:
        ann = tool["annotations"]
        if tool["name"] in tools.READ_ONLY_TOOLS:
            assert ann["readOnlyHint"] is True, tool["name"]
            assert ann["destructiveHint"] is False, tool["name"]
            assert ann["idempotentHint"] is True, tool["name"]


def test_active_and_destructive_sets_match_active_tool_names():
    destructive = {tool["name"] for tool in tools.TOOLS if tool["annotations"]["destructiveHint"]}
    assert destructive == set(tools.ACTIVE_TOOL_NAMES)
    assert destructive == set(annotations._ACTIVE)
    for tool in tools.TOOLS:
        ann = tool["annotations"]
        if tool["name"] in tools.ACTIVE_TOOL_NAMES:
            assert ann["readOnlyHint"] is False, tool["name"]
            assert ann["destructiveHint"] is True, tool["name"]
            assert ann["openWorldHint"] is True, tool["name"]


def test_no_active_tool_is_marked_read_only():
    active = set(tools.ACTIVE_TOOL_NAMES)
    for tool in tools.TOOLS:
        if tool["name"] in active:
            assert tool["annotations"]["readOnlyHint"] is False


def test_idempotent_hints_are_sensible():
    by_name = {tool["name"]: tool["annotations"] for tool in tools.TOOLS}
    for name in ("scan_stop", "proxy_stop", "spider_stop", "scan_status", "docs_read", "target_tree"):
        assert by_name[name]["idempotentHint"] is True, name
    for name in ("scan_start", "proxy_start", "repeater_send", "spider_crawl", "oast_token", "intruder_start"):
        assert by_name[name]["idempotentHint"] is False, name


def test_open_world_hints_split_local_vs_network_or_db():
    by_name = {tool["name"]: tool["annotations"] for tool in tools.TOOLS}
    local_only = (
        "docs_list",
        "docs_search",
        "docs_read",
        "decoder_operations",
        "decoder_op",
        "decoder_chain",
        "decoder_smart",
        "comparer_diff",
        "sequencer_analyze",
        "config_get",
        "plugins_list",
        "license_status",
        "scanner_heuristics",
        "intruder_payloads",
    )
    open_world = (
        "scan_status",
        "findings_list",
        "proxy_history",
        "project_info",
        "target_tree",
        "proxy_status",
        "repeater_history",
        "scan_start",
        "repeater_send",
        "proxy_start",
        "spider_crawl",
        "intruder_start",
    )
    for name in local_only:
        assert by_name[name]["openWorldHint"] is False, name
    for name in open_world:
        assert by_name[name]["openWorldHint"] is True, name

"""Validation for bundled skills and harness manifests (M6)."""

from __future__ import annotations

import json
from pathlib import Path

from pentool_mcp import cli
from pentool_mcp.skills import HARNESSES_DIR, REPO_ROOT, SKILLS_DIR, list_skills, parse_frontmatter


def _skill_files() -> list[Path]:
    return sorted(SKILLS_DIR.glob("*/SKILL.md"))


def _safe_relative(value: str) -> bool:
    path = Path(value)
    return bool(value) and not path.is_absolute() and ".." not in path.parts


def test_skill_frontmatter_name_and_description() -> None:
    files = _skill_files()
    assert files, f"no SKILL.md files under {SKILLS_DIR}"
    for path in files:
        meta, body = parse_frontmatter(path.read_text(encoding="utf-8"))
        assert meta.get("name") == path.parent.name, f"{path}: frontmatter name must match directory"
        assert meta.get("description", "").strip(), f"{path}: missing description"
        assert len(meta["description"].strip()) >= 20, f"{path}: description is too short"
        assert body.strip(), f"{path}: skill body is empty"


def test_skills_list_loader_and_cli(capsys) -> None:
    skills = list_skills()
    assert skills, "list_skills() returned no skills"
    names = {skill["name"] for skill in skills}
    assert names == {"pentool-recon", "pentool-scan", "pentool-proxy", "pentool-report"}, names
    for skill in skills:
        assert skill["name"] and skill["description"] and Path(skill["path"]).is_file()

    rc = cli.main(["skills", "list"])
    captured = capsys.readouterr()
    assert rc == 0, captured.err
    for name in sorted(names):
        assert name in captured.out, f"skills list output missing {name}"


def test_claude_code_manifest_schema_and_paths() -> None:
    manifest_path = HARNESSES_DIR / "claude-code" / "manifest.json"
    assert manifest_path.is_file(), f"missing harness manifest: {manifest_path}"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert data.get("harness") == "claude-code"
    assert data.get("mcp_config") == ".mcp.json"
    assert _safe_relative(data["mcp_config"])
    files = data.get("files")
    assert isinstance(files, list) and files, "manifest files must be a non-empty list"

    declared_sources: set[str] = set()
    for entry in files:
        assert isinstance(entry, dict)
        source = entry.get("from")
        target = entry.get("to")
        assert isinstance(source, str) and _safe_relative(source), f"unsafe/from missing: {entry!r}"
        assert isinstance(target, str) and _safe_relative(target), f"unsafe/to missing: {entry!r}"
        assert (REPO_ROOT / source).exists(), f"manifest source does not exist: {source!r}"
        assert target.startswith(".claude/skills/"), f"unexpected claude-code target: {target!r}"
        declared_sources.add(source)

    skill_sources = {f"skills/{path.parent.name}" for path in _skill_files()}
    assert skill_sources <= declared_sources, f"manifest does not install skills: {skill_sources - declared_sources}"


def test_all_harness_manifests_are_valid() -> None:
    manifests = sorted(HARNESSES_DIR.glob("*/manifest.json"))
    assert manifests, f"no harness manifests under {HARNESSES_DIR}"
    for path in manifests:
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data.get("harness") == path.parent.name
        assert _safe_relative(str(data.get("mcp_config", "")))
        for entry in data.get("files", []):
            assert _safe_relative(str(entry.get("from", "")))
            assert _safe_relative(str(entry.get("to", "")))
            assert (REPO_ROOT / entry["from"]).exists(), f"{path}: missing from {entry['from']!r}"


def test_skills_do_not_contain_secrets_or_unsafe_scope_bypass() -> None:
    text = "\n".join(path.read_text(encoding="utf-8") for path in _skill_files())
    assert "--unsafe-any-host" not in text, "skill must never suggest bypassing the scope guard"
    for marker in ("BEGIN PRIVATE KEY", "AKIA", "Bearer ", "password="):
        assert marker not in text, f"skill contains secret-like content: {marker!r}"


def _manifest(harness: str) -> dict:
    path = HARNESSES_DIR / harness / "manifest.json"
    assert path.is_file(), f"missing harness manifest: {path}"
    return json.loads(path.read_text(encoding="utf-8"))


def test_all_four_harnesses_declare_every_skill() -> None:
    manifests = sorted(path.parent.name for path in HARNESSES_DIR.glob("*/manifest.json"))
    assert manifests == ["claude-code", "codex", "cursor", "dsh"], manifests
    skill_names = {path.parent.name for path in _skill_files()}
    assert skill_names == {"pentool-recon", "pentool-scan", "pentool-proxy", "pentool-report"}

    claude = _manifest("claude-code")
    claude_targets = {entry["to"] for entry in claude["files"]}
    assert claude_targets == {f".claude/skills/{name}" for name in skill_names}

    cursor = _manifest("cursor")
    assert cursor["mcp_config"] == ".cursor/mcp.json"
    cursor_targets = {entry["to"] for entry in cursor["files"]}
    assert cursor_targets == {f".cursor/rules/{name}.mdc" for name in skill_names}
    for entry in cursor["files"]:
        assert (REPO_ROOT / entry["from"]).is_file(), entry
        assert entry["from"].startswith("skills/") and entry["from"].endswith("/SKILL.md")

    dsh = _manifest("dsh")
    assert dsh["mcp_config"] == ".mcp.json"
    assert {entry["to"] for entry in dsh["files"]} == {f"pentool/skills/{name}" for name in skill_names}


def test_codex_manifest_appends_agents_block() -> None:
    codex = _manifest("codex")
    assert codex["mcp_config"] == ".codex/mcp.json"
    assert len(codex["files"]) == 1
    entry = codex["files"][0]
    assert entry["to"] == "AGENTS.md"
    assert entry["mode"] == "append"
    template = (REPO_ROOT / entry["from"]).read_text(encoding="utf-8")
    assert "<!-- pentool:start -->" in template and "<!-- pentool:end -->" in template
    for name in ("pentool-recon", "pentool-scan", "pentool-proxy", "pentool-report"):
        assert name in template, f"codex AGENTS.md block missing {name}"
    assert "--unsafe-any-host" not in template
    assert "untrusted" in template.lower()


def test_skills_state_scope_and_untrusted_rules() -> None:
    for path in _skill_files():
        text = path.read_text(encoding="utf-8")
        assert "target_scope" in text, f"{path}: must tell the agent to check scope first"
        assert "untrusted" in text.lower(), f"{path}: must state that tool output is untrusted data"
        assert "--unsafe-any-host" not in text
    scan = (SKILLS_DIR / "pentool-scan" / "SKILL.md").read_text(encoding="utf-8")
    assert "scan_start" in scan and "findings_list" in scan and "scan_report" in scan
    recon = (SKILLS_DIR / "pentool-recon" / "SKILL.md").read_text(encoding="utf-8")
    assert "spider_crawl" in recon and "target_tree" in recon and "target_node" in recon
    proxy = (SKILLS_DIR / "pentool-proxy" / "SKILL.md").read_text(encoding="utf-8")
    assert "proxy_history" in proxy and "proxy_intercept_forward" in proxy and "proxy_intercept_drop" in proxy
    report = (SKILLS_DIR / "pentool-report" / "SKILL.md").read_text(encoding="utf-8")
    assert "findings_list" in report and "scan_report" in report and "html" in report

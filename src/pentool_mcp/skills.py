"""Bundled skill discovery and frontmatter parsing for pentool-mcp."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_DIR = Path(__file__).resolve().parent
RESOURCES_DIR = PACKAGE_DIR / "resources"
ROOT_SKILLS_DIR = REPO_ROOT / "skills"
ROOT_HARNESSES_DIR = REPO_ROOT / "harnesses"
SKILLS_DIR = ROOT_SKILLS_DIR if ROOT_SKILLS_DIR.is_dir() else RESOURCES_DIR / "skills"
HARNESSES_DIR = ROOT_HARNESSES_DIR if ROOT_HARNESSES_DIR.is_dir() else RESOURCES_DIR / "harnesses"


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Parse a simple `--- key: value ---` frontmatter block."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return {}, text
    meta: dict[str, str] = {}
    for line in lines[1:end]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"').strip("'")
    body = "\n".join(lines[end + 1 :]).lstrip("\n")
    return meta, body


def list_skills(root: Path | None = None) -> list[dict[str, str]]:
    """Return bundled skills with name/description/path, sorted by directory name."""
    base = Path(root) if root is not None else SKILLS_DIR
    skills: list[dict[str, str]] = []
    if not base.is_dir():
        return skills
    for skill_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            continue
        meta, _body = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        skills.append(
            {
                "name": meta.get("name", "").strip(),
                "description": meta.get("description", "").strip(),
                "path": str(skill_md),
            }
        )
    return skills


def load_manifests(root: Path | None = None) -> list[dict[str, Any]]:
    """Return harness manifest dicts with their `manifest_path` attached."""
    base = Path(root) if root is not None else HARNESSES_DIR
    manifests: list[dict[str, Any]] = []
    if not base.is_dir():
        return manifests
    for path in sorted(base.glob("*/manifest.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = {**data, "manifest_path": str(path)}
            manifests.append(data)
    return manifests

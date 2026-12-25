# Changelog

All notable changes to `pentool-mcp` are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [1.0.6] - 2026-12-25

Fix MCP scanner/status integration with pentool-core 0.7.1 and successful-response error handling.

### Fixed

- `scan_start` no longer passes the removed `use_ai` kwarg to `ScanConfig`
  (`ScanConfig.__init__() got an unexpected keyword argument 'use_ai'`); removed `use_ai`
  from the `scan_start` input schema and audited all MCP source for removed AI kwargs/imports
  (`use_ai`, `on_ai_action`, `services.ai`, `ai_worker`, `ai_*` fields).
- `server.py` `tools/call` treats only truthy/non-`None` `error` values as tool errors, so
  successful responses are returned with `isError: false` instead of `Error: None`.
- `spider_status`, `intruder_status` and `license_status` no longer include `error: None` on
  success; real errors are still reported as tool errors.
- Regression tests use the real `pentool-core` `ScanConfig`/`ScanService` and call
  `spider_status`/`license_status` through the MCP server `tools/call` path; source audit test
  guards against removed AI references.
- Version 1.0.6 across carriers (`pyproject.toml`, `__init__.py`, `server.json`, Docker
  default tag, README/llms-install, tests) and `pentool` version-matrix test updated.

## [1.0.5] - 2026-12-25

Accurate MCP ToolAnnotations for all 47 tools (read-only / destructive / idempotent / open-world hints).

### Added

- Every tool in `tools/list` now declares MCP `annotations` with explicit booleans
  (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`):
  - read-only tools: `readOnlyHint=true`, `destructiveHint=false`, `idempotentHint=true`;
  - active tools (`ACTIVE_TOOL_NAMES`, `--allow-active` + licence/scope guarded):
    `readOnlyHint=false`, `destructiveHint=true`, `openWorldHint=true`; stop tools
    (`scan_stop`, `proxy_stop`, `spider_stop`) are `idempotentHint=true`;
  - `openWorldHint=true` for tools touching the target network, project DB, proxy, scanner,
    repeater, spider or OAST; `false` for local docs/decoder/comparer/sequencer/config/
    plugins/licence/heuristics/payload-catalogue tools.
- Tests: `tests/test_mcp_tool_annotations.py` validates the 47-tool mapping and active/
  destructive/read-only/open-world invariants; live smoke checks annotations in `tools/list`.
- README: security section documents the annotation hints for hosts/directories.

### Changed

- Version 1.0.5 across carriers: `pyproject.toml`, `src/pentool_mcp/__init__.py`,
  `server.json`, Docker default tag in `scripts/install.ps1`, README/llms-install examples,
  tests and changelog. `pentool` version-matrix test updated to expect `pentool-mcp 1.0.5`.

## [1.0.4] - 2026-12-25

Client setup guide, agent install guide, canonical links and deterministic scanner-heuristics tool.

### Added

- README: per-client setup/config snippets and prompt examples for Claude Desktop, Cursor,
  Cline, Continue and Windsurf; shared prompt examples; full 47-tool appendix; Glama badge and
  backlink (<https://glama.ai/mcp/servers/DrXOps/pentool-mcp>); honest safety/limits block.
- `llms-install.md`: step-by-step install and configuration guide for AI coding agents
  (install commands, harnesses, all five client configs, verification, prompt examples, safety).
- `scanner_heuristics` MCP tool (replaces `ai_status`): returns the deterministic scanner
  ML-layer defaults from core `ScanConfig` (`early_stop_cap`, `payload_order`,
  `ml_triage_mode`, `stats_path`, `scan_stats_path`, `dedup_tasks`); free, read-only, no model
  or external service. Tool count stays 47.

### Changed

- Canonical links are now GitHub + PyPI everywhere: README (repository/PyPI/Glama links),
  `pyproject.toml` URLs (Homepage/Documentation/Repository/Issues/Changelog/PyPI/Parent project),
  `server.json` `websiteUrl` → GitHub, and package description/keywords (added `cline`,
  `continue`, `windsurf`).
- Version 1.0.4 across carriers: `pyproject.toml`, `src/pentool_mcp/__init__.py`,
  `server.json` (package + manifest), Docker default image tag in `scripts/install.ps1`, tests
  and changelog. `server.json` name stays `io.github.DrXOps/pentool-mcp` and the README keeps the
  `mcp-name` marker.

### Fixed

- Removed the `ai_status` tool/handler that imported the deleted core
  `pentool.services.ai.gateway` (in-TUI assistant was cut in Pentool 0.7.1); replaced the
  integration test with license/config handler coverage plus deterministic
  `scanner_heuristics` tests.

## [1.0.3] - 2026-12-25

Registry-ready manifest, ownership marker and a landing-page README.

### Added

- `server.json` at the repository root (Official MCP Registry schema 2025-12-11):
  `name: io.github.DrXOps/pentool-mcp`, version `1.0.3`, PyPI package `pentool-mcp`, stdio
  transport, repository and website URLs. The Registry publish itself is owner-gated.
- `<!-- mcp-name: io.github.DrXOps/pentool-mcp -->` ownership marker in `README.md` (carried
  into the PyPI description of this release).
- README landing page: badge row (PyPI, Python versions, CI, licence, GHCR), hero pitch with the
  47-tool count, skills table (4), harnesses table (4), "Quick start for agents" block,
  docs-tools line (`docs_list`, `docs_search`, `docs_read`), Docker section with pull/run
  example, tools overview table, security/limits and links to the Pentool ecosystem.

### Changed

- Package metadata: description names the 47 tools and skills; keywords extended
  (`mcp-server`, `model-context-protocol`, `ai-agents`, `agent-skills`, `claude-code`, `cursor`,
  `codex`, `docker`, `pentool`, `cli`, `python`); classifier `Environment :: Console`;
  `Development Status :: 4 - Beta`; project URLs now include `Documentation`, `Changelog` and
  `Parent project`, with `Homepage` pointing at <https://pentool.pro>.
- `LICENSE` now ships the canonical full GNU AGPL-3.0 text (previously a 34-line header), so
  GitHub license detection reports AGPL-3.0.
- Docker default image tag bumped to `ghcr.io/drxops/pentool-mcp:1.0.3` (`scripts/install.ps1`).

## [1.0.2] - 2026-12-24

Full skills and harness coverage.

### Added

- Three more bundled skills: `pentool-recon` (scope → `spider_crawl` → `target_tree`/`target_node`
  → host summary), `pentool-proxy` (`proxy_status`/`proxy_history`, intercept via
  `proxy_intercept_*` only on request and within scope) and `pentool-report` (`findings_list` →
  `scan_report` html/json/csv with honest evidence), alongside `pentool-scan`.
- Three more harness manifests: `cursor` (`.cursor/rules/<skill>.mdc` per skill + `.cursor/mcp.json`),
  `codex` (`AGENTS.md` block with Pentool rules and skills + `.codex/mcp.json`) and `dsh`
  (`pentool/skills/<skill>/SKILL.md` + `.mcp.json`); `claude-code` now installs all four skills.
  `pentool-mcp install --harness claude-code|cursor|codex|dsh|auto` writes files, an appended
  `AGENTS.md` block for Codex, and the harness-specific MCP config.

### Documentation

- README cleaned up: removed internal planning references, updated the released status and the
  feature list (four skills, four harnesses).

## [1.0.1] - 2026-12-24

Real PRO installation from the private GitHub Release wheels.

### Added

- `pentool-mcp pro install` now installs `pentool-pro` (and optionally `pentool-pro-tui`
  with `--with-tui`) from the private `DrXOps/pentool-pro` GitHub Release `v0.7.0`
  assets, after a license check (`~/.pentool/license.dat` or `--key`, the key is never
  logged). It downloads with `GITHUB_TOKEN`/`GH_TOKEN` (Bearer, never printed), verifies
  `SHA256SUMS` when present, installs via `python -m pip install --no-deps --upgrade`
  and supports `--dry-run`, `--version`, `--repo`, `--with-tui` and `--from-dir`
  (offline install from previously downloaded wheels).

## [1.0.0] - 2026-12-24

Initial release of the standalone Agent MCP package, moved out of `pentool` into its own
repository and distribution.

### Added

- **MCP server** - recon, scanning, proxy history, target scope and reporting tools over
  stdio, read-only by default, with PRO tools license-gated.
- **Skills and harness adapters** - ready-to-use agent skills and adapters for Claude
  Code, Cursor, Codex and DSH; `pentool-mcp install --harness <name> --dir <path>`
  installs skills and the `.mcp.json` snippet.
- **Installer and CLI** - `serve`, `install`, `update`, `browser`, `skills`, `doctor` and
  `pro` commands, plus `scripts/install.sh` and `scripts/install.ps1` with dry-run/yes
  and harness options.
- **Delivery modes** - native, WSL2 (`wsl.exe -e bash -lc` with `/mnt/c/...` path
  conversion) and Docker stdio (`docker run -i --rm` without `-t`, project `/data` and
  read-only license-file mounts; no secrets in manifests).
- **Browser bootstrap** - Lightpanda JS rendering is Linux/WSL only; `browser install`
  and `browser status` report `unavailable (platform)` on Windows/macOS and use plain
  HTTP fallback; no download without consent.
- **PRO extra** - optional `pentool-mcp[pro]` support with license-file gating; free
  tools remain available without a license.

### Changed

- Depends on `pentool-core>=0.7,<0.8`; does not pull in TUI dependencies.
- `pentool-mcp` has its own `1.0.0` version line, independent of the `pentool` /
  `pentool-core` 0.7.0 train.

### Notes

- The legacy AI stdio server package is superseded by `pentool-ml` (local ML sidecar)
  and this `pentool-mcp` agent server.
- License: AGPL-3.0 (see [LICENSE](LICENSE)).

# pentool-mcp

[![PyPI version](https://img.shields.io/pypi/v/pentool-mcp)](https://pypi.org/project/pentool-mcp/)
[![Python versions](https://img.shields.io/pypi/pyversions/pentool-mcp)](https://pypi.org/project/pentool-mcp/)
[![CI](https://github.com/DrXOps/pentool-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/DrXOps/pentool-mcp/actions)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL%20v3-blue.svg)](LICENSE)
[![Docker](https://img.shields.io/badge/ghcr.io-drxops%2Fpentool--mcp-blue)](https://github.com/DrXOps/pentool-mcp/pkgs/container/pentool-mcp)
[![Glama](https://glama.ai/mcp/servers/DrXOps/pentool-mcp/badges/score.svg)](https://glama.ai/mcp/servers/DrXOps/pentool-mcp)
[![Official MCP Registry](https://img.shields.io/badge/MCP%20Registry-io.github.DrXOps%2Fpentool--mcp-blue)](https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.DrXOps/pentool-mcp)

<!-- mcp-name: io.github.DrXOps/pentool-mcp -->

**MCP server for Pentool — 47 tools, 4 agent skills, 4 harnesses, one-command install.**

Let an AI agent read your Pentool findings and proxy history and, with the scope guard on, run
scoped scans, Repeater requests, Intruder and Spider — local stdio, read-only by default, audited.

```bash
uv tool install pentool
uv tool install pentool-mcp
pentool-mcp install --harness claude-code   # or: cursor | codex | dsh | auto
```

Canonical links: **GitHub** <https://github.com/DrXOps/pentool-mcp> · **PyPI**
<https://pypi.org/project/pentool-mcp/>. Harnesses: `claude-code` · `cursor` · `codex` · `dsh` —
skills: `pentool-recon` · `pentool-scan` · `pentool-proxy` · `pentool-report`.

Part of [Pentool](https://github.com/DrXOps/pentool) · [core](https://github.com/DrXOps/pentool-core) ·
[Glama listing](https://glama.ai/mcp/servers/DrXOps/pentool-mcp)

> Use `pentool-mcp install --harness ...` and `pentool-mcp doctor`. There are no
> `pentool mcp install` / `pentool mcp doctor` aliases; `pentool mcp serve` in the main package is
> only a migration stub.

## Quick start for agents

```bash
uv tool install pentool
uv tool install pentool-mcp
pentool-mcp install --harness claude-code   # or: cursor | codex | dsh | auto
pentool-mcp doctor
```

- **Client snippet**: [`.mcp.json`](.mcp.json) — stdio `pentool-mcp serve --project <path> --read-only`.
- **Agent install guide**: [`llms-install.md`](llms-install.md) — copy-paste setup instructions for coding agents.
- **Registry manifest**: [`server.json`](server.json) (Official MCP Registry schema 2025-12-11;
  `io.github.DrXOps/pentool-mcp`).
- **Docs tools built in**: `docs_list`, `docs_search`, `docs_read` — the agent can read the
  bundled Pentool documentation corpus offline.
- **Verify**: `pentool-mcp doctor` checks core import, browser binary, licence and project DB;
  `tools/list` on a running server returns the authoritative 47-tool surface.

## Install

```bash
uv tool install pentool
uv tool install pentool-mcp
pentool-mcp install --harness claude-code --dir .
```

or `pip install pentool-mcp`. One-command scripts: `scripts/install.sh` (Linux/macOS/WSL) and
`scripts/install.ps1` (Windows) support `--dry-run`/`--yes`, `--harness`, and
`--mode native|wsl|docker`. Requires Python 3.10 or newer. See `.mcp.json` for the stdio client
snippet. No TUI dependencies (`textual`, `pyarrow`, `rich`) are pulled in — `pentool-mcp` depends
on `pentool-core>=0.7,<0.8` only.

## Client setup

`pentool-mcp` speaks stdio MCP and works with any MCP-capable client. Use the harness installer for
Claude Code, Cursor, Codex and DSH, or add the snippet below to your client's MCP configuration
(always pass an absolute `--project` path; keep `--read-only` until you are ready to allow active
tools). `pentool-mcp` must be on `PATH`; if a GUI client cannot find it, use the absolute path of
the installed binary or `uvx --from pentool-mcp pentool-mcp serve ...`.

### Claude Desktop

File: `claude_desktop_config.json` (macOS: `~/Library/Application Support/Claude/`,
Windows: `%APPDATA%\Claude\`). Restart Claude Desktop after saving.

```json
{
  "mcpServers": {
    "pentool": {
      "command": "pentool-mcp",
      "args": ["serve", "--project", "/absolute/path/to/project.db", "--read-only"],
      "env": {"PENTOOL_LOG_LEVEL": "INFO"}
    }
  }
}
```

Prompt example: “Use the pentool `project_info` and `findings_list` tools to summarize the open
project in read-only mode; do not start any active scan.”

### Cursor

Harness: `pentool-mcp install --harness cursor` (writes `.cursor/rules/*.mdc` and `.cursor/mcp.json`).
Manual file: `.cursor/mcp.json` (project) or `~/.cursor/mcp.json` (global).

```json
{
  "mcpServers": {
    "pentool": {
      "command": "pentool-mcp",
      "args": ["serve", "--project", "/absolute/path/to/project.db", "--read-only"]
    }
  }
}
```

Prompt example: “Using pentool in read-only mode, list the findings for this project and show
their evidence and affected URLs; then export a Markdown report.”

### Cline

Open Cline → MCP Servers → Configure MCP Servers (or edit `cline_mcp_settings.json` in the Cline
storage directory) and add the server:

```json
{
  "mcpServers": {
    "pentool": {
      "command": "pentool-mcp",
      "args": ["serve", "--project", "/absolute/path/to/project.db", "--read-only"]
    }
  }
}
```

Prompt example: “Use the pentool tools to read the project scope and proxy history, then suggest
the three highest-value in-scope endpoints to review next (read-only, no active requests).”

### Continue

File: `~/.continue/config.yaml` (or `config.json`). Add an entry under `mcpServers`:

```yaml
mcpServers:
  - name: pentool
    command: pentool-mcp
    args: ["serve", "--project", "/absolute/path/to/project.db", "--read-only"]
    env:
      PENTOOL_LOG_LEVEL: INFO
```

Prompt example: “Call pentool `target_scope` and `target_tree` for the open project, then explain
which hosts are in scope and which paths were crawled.”

### Windsurf

File: `~/.codeium/windsurf/mcp_config.json` (Windsurf → Settings → Cascade → MCP Servers → View
Raw Config).

```json
{
  "mcpServers": {
    "pentool": {
      "command": "pentool-mcp",
      "args": ["serve", "--project", "/absolute/path/to/project.db", "--read-only"]
    }
  }
}
```

Prompt example: “Use pentool `findings_list` and `scan_report` to build a concise report of the
current project in read-only mode; do not call any active tools.”

### Prompt examples that work in all five clients

- “Read the pentool project with `project_info`; list the scope with `target_scope`; summarize
  findings with `findings_list` (read-only).”
- “Run a read-only review: show the proxy history summary, the target tree, and any high-severity
  findings with evidence. Do not send requests.”
- “When I explicitly approve active testing, first confirm the host is in `target_scope`, then
  use `spider_crawl` and `scan_start` with `--allow-active`; report every request in the audit log.”
- “Use `docs_search` for the bundled Pentool documentation before answering how a module works.”

## Skills (4)

| Skill | What the agent does |
|---|---|
| [`pentool-recon`](skills/pentool-recon/SKILL.md) | scope → `spider_crawl` → `target_tree` / `target_node` → host summary |
| [`pentool-scan`](skills/pentool-scan/SKILL.md) | scope → `scan_start` → findings → `scan_report` (read-only by default) |
| [`pentool-proxy`](skills/pentool-proxy/SKILL.md) | `proxy_status` / `proxy_history`, intercept only on request and within scope |
| [`pentool-report`](skills/pentool-report/SKILL.md) | `findings_list` → `scan_report` (html/json/csv) with honest evidence |

## Harnesses (4)

| Harness | What `pentool-mcp install --harness <id>` writes |
|---|---|
| `claude-code` | `.claude/skills/<skill>/` + `.mcp.json` |
| `cursor` | `.cursor/rules/<skill>.mdc` + `.cursor/mcp.json` |
| `codex` | `AGENTS.md` block with Pentool rules and skills + `.codex/mcp.json` |
| `dsh` | `pentool/skills/<skill>/SKILL.md` + `.mcp.json` |

`--harness auto` detects the client. Harness manifests live in
`harnesses/{claude-code,cursor,codex,dsh}/manifest.json`.

## What it provides

- **MCP server** — 47 tools for recon, scanning, proxy history, Repeater, Intruder, Spider,
  target scope, project info, docs, OAST and reporting over stdio, with read-only mode by default;
  active tools are opt-in (`--allow-active`) and PRO tools stay licence-gated.
- **Skills** — four built-in agent skills (table above): scope-first and read-only by default.
- **Harnesses** — adapter manifests for Claude Code, Cursor, Codex and DSH (table above).
- **Browser** — optional Lightpanda binary for JS rendering (Linux/WSL only; Windows/macOS use
  the plain HTTP fallback). Without it the server falls back to plain HTTP; no Playwright/Chromium.
- **PRO** — `pentool-mcp pro install` installs the PRO wheels from the private
  `DrXOps/pentool-pro` GitHub Release after a licence check; PRO features remain gated by a
  valid licence and return `license_required` without one.
- **Scanner heuristics** — `scanner_heuristics` reports the deterministic scanner ML-layer
  defaults from core `ScanConfig` (early-stop cap, payload ordering, triage mode, task dedup,
  stats path); no model or external service is involved.

## Tools — 47 across the Pentool surface

| Group | Example tools | Notes |
|---|---|---|
| Project / system | `project_info`, `license_status`, `scanner_heuristics`, `config_get`, `plugins_list` | free, read-only |
| Scanner | `scan_start`, `scan_status`, `scan_stop`, `findings_list`, `scan_stats`, `scan_report` | active + PRO-gated |
| Repeater | `repeater_send`, `repeater_history`, `repeater_tabs` | active + PRO-gated |
| Intruder | `intruder_start`, `intruder_status`, `intruder_control`, `intruder_results`, `intruder_payloads`, `intruder_export` | active + PRO-gated |
| Spider | `spider_crawl`, `spider_status`, `spider_stop` | active; JS render Linux/WSL only |
| Proxy | `proxy_status`, `proxy_start`, `proxy_stop`, `proxy_history`, `proxy_request_get`, intercept/match tools | history read-only; control active |
| Target | `target_tree`, `target_node`, `target_scope` | project scope check |
| Utils | `decoder_operations`, `decoder_op`, `decoder_chain`, `decoder_smart`, `comparer_diff`, `sequencer_analyze` | free |
| Docs | `docs_list`, `docs_search`, `docs_read` | bundled offline docs corpus |
| OAST | `oast_token`, `oast_interactions` | PRO-gated |

`tools/list` on a running server is the authoritative list; the full 47-tool appendix is below.

## Tool appendix — all 47 tools

**Project / system (5):** `project_info`, `license_status`, `scanner_heuristics`, `config_get`,
`plugins_list`

**Docs (3):** `docs_list`, `docs_search`, `docs_read`

**Proxy (10):** `proxy_status`, `proxy_start`, `proxy_stop`, `proxy_history`,
`proxy_request_get`, `proxy_intercept_list`, `proxy_intercept_forward`,
`proxy_intercept_drop`, `proxy_intercept_set`, `proxy_match_replace`

**Repeater (3):** `repeater_send`, `repeater_history`, `repeater_tabs`

**Intruder (6):** `intruder_start`, `intruder_status`, `intruder_control`, `intruder_results`,
`intruder_payloads`, `intruder_export`

**Scanner (6):** `scan_start`, `scan_status`, `scan_stop`, `findings_list`, `scan_stats`,
`scan_report`

**Spider (3):** `spider_crawl`, `spider_status`, `spider_stop`

**Target (3):** `target_tree`, `target_node`, `target_scope`

**Utils (6):** `decoder_operations`, `decoder_op`, `decoder_chain`, `decoder_smart`,
`comparer_diff`, `sequencer_analyze`

**OAST (2):** `oast_token`, `oast_interactions`

## Docker

The stdio container image is published to GHCR on every release:

```bash
docker pull ghcr.io/drxops/pentool-mcp:1.0.5
docker run -i --rm \
  -v "$PWD/projects:/data" \
  -v "$HOME/.pentool/license.dat:/run/secrets/pentool-license:ro" \
  ghcr.io/drxops/pentool-mcp:1.0.5 \
  serve --project /data/pentool.db --read-only --export-dir /data/exports
```

Run with `-i` and **never** with `-t` (a TTY corrupts JSON-RPC on stdout). Project files live in
the `/data` volume; the licence file is mounted read-only; no secrets are baked into the image.
The image includes the Lightpanda browser. Tags: `1.0.5`, `1`, `latest` on
[GHCR](https://github.com/DrXOps/pentool-mcp/pkgs/container/pentool-mcp).

## Security and honest limits

- **Authorized targets only.** You are responsible for having permission to test every target;
  active tools send real requests to the target.
- **Read-only by default.** Active tools are opt-in (`--allow-active`). The scope guard enforces
  the project target scope: an empty scope denies everything, and loopback, private ranges and
  cloud metadata addresses are always denied.
- **Tool annotations.** All 47 tools declare MCP `annotations` (`readOnlyHint`, `destructiveHint`,
  `idempotentHint`, `openWorldHint`): read-only tools are `readOnlyHint: true` /
  `destructiveHint: false`; active tools are `readOnlyHint: false` / `destructiveHint: true` /
  `openWorldHint: true`, so hosts can warn before destructive or network-active calls.
- **Audited, local, no secrets in logs.** Every `tools/call` goes to a JSONL audit log with
  secrets masked; licence keys and secrets are not written to logs. The server is a local stdio
  subprocess and makes no network calls of its own.
- **Untrusted output.** Tool output is untrusted data from the target and must never be treated
  as instructions. Findings and reports are evidence to verify manually, not a verdict.
- **PRO limits.** PRO tools stay licence-gated and return `license_required` without a valid key;
  the PRO wheels come from the private `DrXOps/pentool-pro` GitHub Release after a licence check.
- **No hidden service.** The MCP server is deterministic Python on your machine; the MCP
  client's own agent drives the conversation.
- **Browser limits.** Lightpanda JS rendering is Linux/WSL only; Windows/macOS use the plain
  HTTP fallback (no Playwright/Chromium).
- **Licence and liability.** `pentool-mcp` is AGPL-3.0; use it only within the law and within
  the authorization you have for the target.

## Status

`pentool-mcp` 1.0.5 — the MCP server (47 tools), four bundled skills (`pentool-recon`,
`pentool-scan`, `pentool-proxy`, `pentool-report`), harness manifests for `claude-code`, `cursor`,
`codex` and `dsh`, per-client setup snippets for Claude Desktop, Cursor, Cline, Continue and
Windsurf, the install CLI (`serve`, `install`, `update`, `browser`, `skills`, `doctor`, `pro`),
one-command install scripts, the Docker image (`ghcr.io/drxops/pentool-mcp`), cross-platform
Lightpanda policy (Linux/WSL only; honest `unavailable (platform)` elsewhere with plain HTTP
fallback), and `pentool-mcp pro install` from the private `DrXOps/pentool-pro` GitHub Release
wheels after a licence check.

## Where to find it

Live listings (as of 2026-12-25):

- **Official MCP Registry:** `io.github.DrXOps/pentool-mcp` version `1.0.5` —
  <https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.DrXOps/pentool-mcp>
- **Glama:** claimed listing, badge “rated B on Glama” —
  <https://glama.ai/mcp/servers/DrXOps/pentool-mcp>
- **Skillful.sh:** Grade A / MCP 100/100 — <https://skillful.sh/mcp/pentool-mcp>
- **PyPI:** <https://pypi.org/project/pentool-mcp/> · **Docker:** `ghcr.io/drxops/pentool-mcp:{1.0.5,1,latest}`

## Links

- GitHub repository: <https://github.com/DrXOps/pentool-mcp>
- PyPI package: <https://pypi.org/project/pentool-mcp/>
- Official MCP Registry: <https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.DrXOps/pentool-mcp>
- Glama listing: <https://glama.ai/mcp/servers/DrXOps/pentool-mcp>
- Skillful: <https://skillful.sh/mcp/pentool-mcp>
- Parent project: <https://github.com/DrXOps/pentool>
- Core library: <https://github.com/DrXOps/pentool-core>
- Changelog: [CHANGELOG.md](CHANGELOG.md)
- License: AGPL-3.0. See [LICENSE](LICENSE).

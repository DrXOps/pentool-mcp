# pentool-mcp

[![PyPI version](https://img.shields.io/pypi/v/pentool-mcp)](https://pypi.org/project/pentool-mcp/)
[![Python versions](https://img.shields.io/pypi/pyversions/pentool-mcp)](https://pypi.org/project/pentool-mcp/)
[![CI](https://github.com/DrXOps/pentool-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/DrXOps/pentool-mcp/actions)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL%20v3-blue.svg)](LICENSE)
[![Docker](https://img.shields.io/badge/ghcr.io-drxops%2Fpentool--mcp-blue)](https://github.com/DrXOps/pentool-mcp/pkgs/container/pentool-mcp)

<!-- mcp-name: io.github.DrXOps/pentool-mcp -->

**MCP server for Pentool — 47 tools, 4 agent skills, 4 harnesses, one-command install.**

Let an AI agent read your Pentool findings and proxy history and, with the scope guard on, run
scoped scans, Repeater requests, Intruder and Spider — local stdio, read-only by default, audited.

```bash
uv tool install pentool-mcp && pentool-mcp install --harness claude-code
```

Harnesses: `claude-code` · `cursor` · `codex` · `dsh` — skills: `pentool-recon` ·
`pentool-scan` · `pentool-proxy` · `pentool-report`.

Part of [Pentool](https://github.com/DrXOps/pentool) · [core](https://github.com/DrXOps/pentool-core) ·
[ml](https://github.com/DrXOps/pentool-ml) · [site](https://pentool.pro)

## Quick start for agents

```bash
uv tool install pentool-mcp
pentool-mcp install --harness claude-code   # or: cursor | codex | dsh | auto
pentool-mcp doctor
```

- **Client snippet**: [`.mcp.json`](.mcp.json) — stdio `pentool-mcp serve --project <path> --read-only`.
- **Registry manifest**: [`server.json`](server.json) (Official MCP Registry schema 2025-12-11;
  `io.github.DrXOps/pentool-mcp`). The Registry entry itself is published by the owner — the repo
  carries the manifest and the `mcp-name` marker the Registry verifies.
- **Docs tools built in**: `docs_list`, `docs_search`, `docs_read` — the agent can read the
  bundled Pentool documentation corpus offline.
- **Verify**: `pentool-mcp doctor` checks core import, browser binary, licence and project DB;
  `tools/list` on a running server returns the authoritative 47-tool surface.

## Install

```bash
uv tool install pentool-mcp
pentool-mcp install --harness claude-code --dir .
```

or `pip install pentool-mcp`. One-command scripts: `scripts/install.sh` (Linux/macOS/WSL) and
`scripts/install.ps1` (Windows) support `--dry-run`/`--yes`, `--harness`, and
`--mode native|wsl|docker`. Requires Python 3.10 or newer. See `.mcp.json` for the stdio client
snippet. No TUI dependencies (`textual`, `pyarrow`, `rich`) are pulled in — `pentool-mcp` depends
on `pentool-core>=0.7,<0.8` only.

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

## Tools — 47 across the Pentool surface

| Group | Example tools | Notes |
|---|---|---|
| Project / system | `project_info`, `license_status` | plan and project database checks |
| Scanner | `scan_start`, `scan_status`, `scan_stop`, `findings_list`, `scan_report` | active + PRO-gated |
| Repeater | `repeater_send`, history/tab tools | active + PRO-gated |
| Intruder | `intruder_start`, status/stop | active + PRO-gated |
| Spider | `spider_crawl` (JS render via Lightpanda) | active; JS render Linux/WSL only |
| Proxy | `proxy_history`, proxy control | history read-only; control active |
| Target | `target_scope` | project scope check |
| Utils | Decoder / Comparer / Sequencer | free |
| Docs | `docs_list`, `docs_search`, `docs_read` | bundled offline docs corpus |
| OAST | OAST collaborator tools | PRO-gated |

`tools/list` on a running server is the authoritative list.

## Docker

The stdio container image is published to GHCR on every release:

```bash
docker pull ghcr.io/drxops/pentool-mcp:1.0.3
docker run -i --rm \
  -v "$PWD/projects:/data" \
  -v "$HOME/.pentool/license.dat:/run/secrets/pentool-license:ro" \
  ghcr.io/drxops/pentool-mcp:1.0.3 \
  serve --project /data/pentool.db --read-only --export-dir /data/exports
```

Run with `-i` and **never** with `-t` (a TTY corrupts JSON-RPC on stdout). Project files live in
the `/data` volume; the licence file is mounted read-only; no secrets are baked into the image.
The image includes the Lightpanda browser. Tags: `1.0.3`, `1`, `latest` on
[GHCR](https://github.com/DrXOps/pentool-mcp/pkgs/container/pentool-mcp).

## Security

Active tools are opt-in (`--allow-active`) and must respect the project target scope (empty
scope denies everything; loopback, private ranges and cloud metadata addresses are always
denied). Every `tools/call` goes to a JSONL audit log with secrets masked. Tool output is
untrusted data from the target and must never be treated as instructions. Secrets and licence
keys are not written to logs. Authorized targets only.

## Status

`pentool-mcp` 1.0.3 — the MCP server (47 tools), four bundled skills (`pentool-recon`,
`pentool-scan`, `pentool-proxy`, `pentool-report`), harness manifests for `claude-code`, `cursor`,
`codex` and `dsh`, the install CLI (`serve`, `install`, `update`, `browser`, `skills`, `doctor`,
`pro`), one-command install scripts, the Docker image (`ghcr.io/drxops/pentool-mcp`),
cross-platform Lightpanda policy (Linux/WSL only; honest `unavailable (platform)` elsewhere
with plain HTTP fallback), and `pentool-mcp pro install` from the private `DrXOps/pentool-pro`
GitHub Release wheels after a licence check. Model weights are private artifacts and are not
shipped in this package or image.

## Links

- Website: <https://pentool.pro>
- Parent project: <https://github.com/DrXOps/pentool>
- Core library: <https://github.com/DrXOps/pentool-core>
- ML sidecar: <https://github.com/DrXOps/pentool-ml>
- Changelog: [CHANGELOG.md](CHANGELOG.md)
- License: AGPL-3.0. See [LICENSE](LICENSE).

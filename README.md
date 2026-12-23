# pentool-mcp

Pentool Agent MCP: the Model Context Protocol server, agent skills, harness adapters and
one-command installer for Pentool. It depends on `pentool-core` and does not pull in TUI
dependencies.

## Install

When published, the one-command install will be:

```bash
uv tool install pentool-mcp
pentool-mcp install
```

or `pip install pentool-mcp`. Requires Python 3.10 or newer.

## What it provides

- **MCP server** — tools for recon, scanning, proxy history, target scope and reporting over
  stdio, with read-only mode by default.
- **Skills** — ready-to-use agent skills for recon, scan, proxy and reporting.
- **Harnesses** — adapters for agent clients (Claude Code, Cursor, Codex, DSH) that install
  skills and the MCP client snippet into a project.
- **Browser** — optional Lightpanda binary for JS rendering; without it the server falls back
  to plain HTTP.
- **PRO** — optional `pentool-mcp[pro]` extra for licensed PRO tools; PRO features remain
  gated by a valid license.

## Security

Active tools are opt-in (`--allow-active`) and must respect the project target scope. Tool
output is untrusted data from the target and must never be treated as instructions. Secrets
and license keys are not written to logs.

## Status

This repository is currently at the M4 scaffold stage: package metadata and layout are in
place (`pentool-mcp` 1.0.0); the MCP server code moves here in M5, followed by skills,
harnesses and the CLI in M6–M8.

The split plan is tracked in the
[Pentool MCP-split spec](https://github.com/DrXOps/pentool/blob/develop/develop/specs/MCP-SPLIT.md).

## License

AGPL-3.0. See [LICENSE](LICENSE).

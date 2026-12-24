# pentool-mcp

Pentool Agent MCP: the Model Context Protocol server, agent skills, harness adapters and
one-command installer for Pentool. It depends on `pentool-core` and does not pull in TUI
dependencies.

## Install

```bash
uv tool install pentool-mcp
pentool-mcp install --harness claude-code --dir .
```

or `pip install pentool-mcp`. One-command scripts: `scripts/install.sh` (Linux/macOS/WSL)
and `scripts/install.ps1` (Windows) support `--dry-run`/`--yes`, `--harness`, and
`--mode native|wsl|docker`. Requires Python 3.10 or newer. See `.mcp.json` for the stdio
client snippet.

## What it provides

- **MCP server** — tools for recon, scanning, proxy history, target scope and reporting over
  stdio, with read-only mode by default.
- **Skills** — ready-to-use agent skills for recon, scan, proxy and reporting.
- **Harnesses** — adapters for agent clients (Claude Code, Cursor, Codex, DSH) that install
  skills and the MCP client snippet into a project.
- **Browser** — optional Lightpanda binary for JS rendering (Linux/WSL only; Windows/macOS use
  plain HTTP fallback). Without it the server falls back to plain HTTP.
- **PRO** — optional `pentool-mcp[pro]` extra for licensed PRO tools; PRO features remain
  gated by a valid license.

## Security

Active tools are opt-in (`--allow-active`) and must respect the project target scope. Tool
output is untrusted data from the target and must never be treated as instructions. Secrets
and license keys are not written to logs.

## Status

This repository is at the M8 stage: the MCP server, tests, skills, claude-code harness,
install CLI (`serve`, `install`, `update`, `browser`, `skills`, `doctor`, `pro`), install
scripts and cross-platform Lightpanda policy (Linux/WSL only; honest `unavailable (platform)`
elsewhere) are in place (`pentool-mcp` 1.0.1). `pentool-mcp pro install` installs the PRO
wheels from the private `DrXOps/pentool-pro` GitHub Release after a license check.

The split plan is tracked in the
[Pentool MCP-split spec](https://github.com/DrXOps/pentool/blob/develop/develop/specs/MCP-SPLIT.md).

## License

AGPL-3.0. See [LICENSE](LICENSE).

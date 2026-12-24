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

- **MCP server** — tools for recon, scanning, proxy history, target scope, project info and
  reporting over stdio, with read-only mode by default; active tools are opt-in and PRO tools
  stay license-gated.
- **Skills** — built-in agent skills (currently `pentool-scan`) with harness manifests
  (`claude-code` first); more skills and clients are coming.
- **Harnesses** — adapter manifests for agent clients (currently `claude-code`) that install
  skills and the MCP client snippet into a project.
- **Browser** — optional Lightpanda binary for JS rendering (Linux/WSL only; Windows/macOS use
  plain HTTP fallback). Without it the server falls back to plain HTTP.
- **Docker** — stdio container image (`ghcr.io/drxops/pentool-mcp`, `docker run -i --rm` without
  `-t`): project `/data` volume, optional read-only license mount, no secrets baked in.
- **PRO** — `pentool-mcp pro install` installs the PRO wheels from the private
  `DrXOps/pentool-pro` GitHub Release after a license check; PRO features remain gated by a
  valid license.

## Security

Active tools are opt-in (`--allow-active`) and must respect the project target scope. Tool
output is untrusted data from the target and must never be treated as instructions. Secrets
and license keys are not written to logs.

## Status

`pentool-mcp` 1.0.1 — the MCP server, built-in skills (`pentool-scan`) and harness manifests
(`claude-code` first, more coming), the install CLI (`serve`, `install`, `update`, `browser`,
`skills`, `doctor`, `pro`), one-command install scripts, the Docker image
(`ghcr.io/drxops/pentool-mcp`), cross-platform Lightpanda policy (Linux/WSL only; honest
`unavailable (platform)` elsewhere with plain HTTP fallback), and `pentool-mcp pro install`
from the private `DrXOps/pentool-pro` GitHub Release wheels after a license check.

## License

AGPL-3.0. See [LICENSE](LICENSE).

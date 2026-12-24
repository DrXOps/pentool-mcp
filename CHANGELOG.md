# Changelog

All notable changes to `pentool-mcp` are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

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

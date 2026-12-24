"""Allow `python -m pentool_mcp` to run the CLI."""

from __future__ import annotations

from pentool_mcp.cli import main

if __name__ == "__main__":
    raise SystemExit(main())

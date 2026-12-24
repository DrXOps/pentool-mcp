# pentool-mcp — container image (MCP-SPLIT M7b, supply mode C: stdio in Docker)
#
# Multi-stage: install pentool-mcp into a slim Python venv (build stage), then
# copy the venv into a clean runtime image with the Lightpanda binary and a
# non-root user. The MCP server speaks JSON-RPC over stdio: run with
# `docker run -i --rm ...` and never with `-t` (a TTY corrupts stdout).
#
# No secrets are baked into the image: the PRO licence is mounted read-only at
# /run/secrets/pentool-license (or passed by env var name in the harness
# manifest), and the ML model is NOT included — AI tools degrade gracefully
# without it. Nothing licence-related is COPY'd into any layer.

# ---- build stage: install pentool-core + pentool-mcp into a venv ----
FROM python:3.12-slim AS build

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /build

# pentool-core is on PyPI since 0.7.0: install it from the index by default.
# The git fallback (CORE_FROM=git) is kept for pre-release builds, but the slim
# base image has no git binary, so use it only with an added git package.
# PRO (extra "pro") is owner-gated — pass EXTRAS=pro only in an owner-run build
# with a private index configured at build time (never bake credentials into
# this file or the image).
ARG CORE_REF=main
ARG CORE_FROM=pypi
ARG EXTRAS=""

RUN uv venv /opt/mcp-venv \
 && if [ "$CORE_FROM" = "pypi" ]; then \
      uv pip install --python /opt/mcp-venv/bin/python "pentool-core>=0.7,<0.8"; \
    else \
      apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*; \
      uv pip install --python /opt/mcp-venv/bin/python "pentool-core @ git+https://github.com/DrXOps/pentool-core@${CORE_REF}"; \
    fi

COPY . /build
RUN uv pip install --python /opt/mcp-venv/bin/python "/build${EXTRAS:+[$EXTRAS]}" --no-cache

# ---- runtime stage ----
FROM python:3.12-slim

LABEL org.opencontainers.image.title="pentool-mcp" \
      org.opencontainers.image.description="Pentool Agent MCP server (stdio JSON-RPC), skills and Lightpanda browser" \
      org.opencontainers.image.source="https://github.com/DrXOps/pentool-mcp" \
      org.opencontainers.image.url="https://github.com/DrXOps/pentool-mcp" \
      org.opencontainers.image.licenses="AGPL-3.0"

COPY --from=build /opt/mcp-venv /opt/mcp-venv
ENV PATH="/opt/mcp-venv/bin:${PATH}"

# Non-root user (uid 1000) owning the /data project directory.
RUN useradd --create-home --uid 1000 --shell /usr/sbin/nologin pentool \
 && mkdir -p /data \
 && chown pentool:pentool /data

# Lightpanda binary — the only JS engine (amd64 / arm64 release assets).
ARG LIGHTPANDA_VERSION=0.3.7
RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends curl ca-certificates; \
    rm -rf /var/lib/apt/lists/*; \
    ARCH="$(uname -m)"; case "$ARCH" in \
      x86_64) LP_ARCH="x86_64" ;; \
      aarch64|arm64) LP_ARCH="aarch64" ;; \
      *) echo "unsupported arch: $ARCH"; exit 1 ;; \
    esac; \
    curl -fsSL -o /usr/local/bin/lightpanda \
      "https://github.com/lightpanda-io/browser/releases/download/${LIGHTPANDA_VERSION}/lightpanda-${LP_ARCH}-linux"; \
    chmod +x /usr/local/bin/lightpanda

USER pentool
WORKDIR /home/pentool

# /data holds the project DB, exports/ and the MCP audit log (PENTOOL_MCP_AUDIT_PATH).
ENV HOME=/home/pentool \
    PENTOOL_MCP_AUDIT_PATH=/data/mcp_audit.jsonl

VOLUME ["/data"]
# Only needed when an active proxy is started inside the container
# (docker run -p 127.0.0.1:8080:8080 ...).
EXPOSE 8080

# MCP v1 has no HTTP endpoint: doctor checks the environment (core import,
# Lightpanda binary, licence presence, /data writability).
HEALTHCHECK --interval=60s --timeout=10s --start-period=10s --retries=3 \
  CMD pentool-mcp doctor || exit 1

ENTRYPOINT ["pentool-mcp"]
CMD ["--help"]

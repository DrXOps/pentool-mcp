"""Docker image invariants and docker-mode harness config for pentool-mcp (M7b).

Static checks only — these guard the supply-mode-C contract from MCP-SPLIT §5.6:
the image is multi-stage, carries Lightpanda 0.3.7 for amd64/arm64, runs as a
non-root user with the right entrypoint/volume/healthcheck, never bakes a
licence/model/secret into a layer, the docker harness manifest runs the server
with `-i` and without `-t`, and the publish workflow stays owner-gated (tag →
PyPI trusted publishing + GHCR buildx multi-arch).
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from pentool_mcp import install

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = ROOT / "Dockerfile"
PUBLISH_YML = ROOT / ".github" / "workflows" / "publish.yml"
CI_YML = ROOT / ".github" / "workflows" / "ci.yml"


def _dockerfile_lines() -> list[str]:
    assert DOCKERFILE.is_file(), "Dockerfile is missing"
    return DOCKERFILE.read_text(encoding="utf-8").splitlines()


def _instructions(prefix: str) -> list[str]:
    return [line.strip() for line in _dockerfile_lines() if line.strip().upper().startswith(prefix)]


def test_dockerfile_is_multistage_and_uses_slim_python() -> None:
    lines = _dockerfile_lines()
    froms = [line for line in lines if line.strip().upper().startswith("FROM ")]
    assert len(froms) >= 2, "expected a build stage and a runtime stage"
    assert all("python:3.12-slim" in line for line in froms), f"unexpected base images: {froms}"
    assert any(line.strip().endswith("AS build") for line in froms), "build stage must be named 'build'"


def test_dockerfile_lightpanda_pinned_for_amd64_and_arm64() -> None:
    text = "\n".join(_dockerfile_lines())
    assert "ARG LIGHTPANDA_VERSION=0.3.7" in text
    assert "uname -m" in text
    assert "x86_64)" in text and "aarch64|arm64)" in text
    assert "/usr/local/bin/lightpanda" in text
    assert "lightpanda-${LP_ARCH}-linux" in text


def test_dockerfile_entrypoint_volume_expose_healthcheck() -> None:
    text = "\n".join(_dockerfile_lines())
    assert any(line.strip() == 'ENTRYPOINT ["pentool-mcp"]' for line in _dockerfile_lines())
    assert any(line.strip() == 'CMD ["--help"]' for line in _dockerfile_lines())
    assert any(line.strip() == 'VOLUME ["/data"]' for line in _dockerfile_lines())
    assert any(line.strip() == "EXPOSE 8080" for line in _dockerfile_lines())
    assert re.search(r"HEALTHCHECK[\s\S]*?pentool-mcp doctor", text), "HEALTHCHECK must run `pentool-mcp doctor`"


def test_dockerfile_runs_as_non_root_user() -> None:
    users = _instructions("USER ")
    assert users, "Dockerfile must drop privileges with USER"
    assert users[-1].split()[-1] == "pentool", f"last USER instruction must be pentool, got {users[-1]!r}"
    assert any("uid 1000" in line for line in _dockerfile_lines()), "useradd must pin uid 1000"
    assert any(line.strip().upper().startswith("RUN ") and "useradd" in line for line in _dockerfile_lines())


def test_dockerfile_installs_core_and_supports_owner_pro_build() -> None:
    text = "\n".join(_dockerfile_lines())
    # pentool-core is on PyPI since 0.7.0: pypi is the default source, git is the fallback.
    assert "git+https://github.com/DrXOps/pentool-core" in text
    assert "CORE_FROM" in text and "CORE_REF" in text
    assert "ARG CORE_FROM=pypi" in text
    assert "pentool-core>=0.7,<0.8" in text
    # PRO is owner-gated: only an explicit build arg turns the extra on.
    assert 'ARG EXTRAS=""' in text
    assert "${EXTRAS:+[$EXTRAS]}" in text


def test_dockerfile_bakes_no_secrets_licence_or_model() -> None:
    lines = _dockerfile_lines()
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        upper = stripped.upper()
        if upper.startswith("COPY"):
            lowered = stripped.lower()
            assert "license" not in lowered, f"licence file copied into image: {stripped}"
            assert "secret" not in lowered, f"secret file copied into image: {stripped}"
            assert ".env" not in lowered, f"env file copied into image: {stripped}"
            assert "gguf" not in lowered and "models" not in lowered, f"model data copied into image: {stripped}"
        if upper.startswith(("ENV ", "ARG ")):
            for name, value in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)=([^\s]+)", stripped):
                if re.search(r"token|secret|password|api[_-]?key|licen[cs]e", name, re.I):
                    raise AssertionError(f"secret-like build env with a literal value: {name}={value}")
    text = "\n".join(lines)
    assert ".gguf" not in text, "the ML model must not be baked into the MCP image"
    instructions = "\n".join(line for line in lines if not line.strip().startswith("#"))
    assert "/run/secrets/pentool-license" not in instructions, (
        "the licence is a runtime mount only — never referenced inside image instructions"
    )


def test_docker_harness_config_uses_dash_i_without_tty(tmp_path) -> None:
    project_dir = tmp_path / "projects"
    config = install.build_mcp_config(
        mode="docker",
        project_db=project_dir / install.DEFAULT_PROJECT_DB,
        project_dir=project_dir,
        image=install.DEFAULT_IMAGE,
    )
    entry = config["mcpServers"]["pentool"]
    args: list[str] = entry["args"]
    assert entry["command"] == "docker"
    assert args[0] == "run"
    assert "-i" in args, "stdio MCP needs -i to keep stdin open"
    assert "--rm" in args
    assert "-t" not in args and "--tty" not in args, "a TTY corrupts JSON-RPC on stdout"
    assert install.DEFAULT_IMAGE in args
    assert install.DEFAULT_IMAGE == "ghcr.io/drxops/pentool-mcp:1.0.3"
    assert f"{project_dir.resolve().as_posix()}:/data" in args
    assert any(arg.endswith(":/run/secrets/pentool-license:ro") for arg in args)
    assert "serve" in args
    assert args[args.index("--project") + 1] == f"/data/{install.DEFAULT_PROJECT_DB}"
    assert "--read-only" in args
    assert args[args.index("--export-dir") + 1] == "/data/exports"
    # Names/paths only — no credential value may ever appear in the manifest.
    assert not any(re.search(r"(sk-|ghp_|PTOOL-|pypi-|eyJhbGci)", arg) for arg in args)


def test_docker_harness_config_uses_default_image_when_omitted(tmp_path) -> None:
    config = install.build_mcp_config(
        mode="docker",
        project_db=tmp_path / "p.db",
        project_dir=tmp_path,
        image=None,
    )
    args = config["mcpServers"]["pentool"]["args"]
    assert install.DEFAULT_IMAGE in args


def _load_yaml(path: Path) -> dict:
    assert path.is_file(), f"missing workflow: {path}"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _on_block(workflow: dict) -> dict:
    # PyYAML (YAML 1.1) parses the bare key `on` as boolean True.
    on = workflow.get("on", workflow.get(True))
    assert isinstance(on, dict), "workflow must declare triggers"
    return on


def test_publish_workflow_pypi_and_ghcr_contract() -> None:
    workflow = _load_yaml(PUBLISH_YML)
    on = _on_block(workflow)
    tags = (on.get("push") or {}).get("tags") or []
    assert any(str(tag).startswith("v") for tag in tags), f"publish must trigger on v* tags, got {tags}"

    jobs = workflow["jobs"]
    assert "pypi" in jobs and "docker" in jobs

    pypi = jobs["pypi"]
    env = pypi.get("environment")
    env_name = env.get("name") if isinstance(env, dict) else env
    assert env_name == "pypi", "PyPI trusted publishing requires environment: pypi"
    assert (pypi.get("permissions") or {}).get("id-token") == "write"
    pypi_steps = pypi["steps"]
    assert any("pypa/gh-action-pypi-publish" in str(step.get("uses", "")) for step in pypi_steps)
    assert all("password" not in step for step in pypi_steps), "no password secret in the pypi job"

    docker = jobs["docker"]
    assert (docker.get("permissions") or {}).get("packages") == "write"
    docker_steps = docker["steps"]
    uses = [str(step.get("uses", "")) for step in docker_steps]
    assert any("docker/setup-qemu-action" in use for use in uses)
    assert any("docker/setup-buildx-action" in use for use in uses)
    assert any("docker/login-action" in use for use in uses)
    build_steps = [step for step in docker_steps if "docker/build-push-action" in str(step.get("uses", ""))]
    assert len(build_steps) == 1
    with_block = build_steps[0]["with"]
    platforms = str(with_block.get("platforms", ""))
    assert "linux/amd64" in platforms and "linux/arm64" in platforms
    assert with_block.get("push") is True
    image_tags = str(with_block.get("tags", ""))
    assert "ghcr.io/drxops/pentool-mcp:" in image_tags
    assert str(with_block.get("file", "Dockerfile")) == "Dockerfile"


def test_publish_and_ci_workflows_hold_no_literal_secrets() -> None:
    for path in (PUBLISH_YML, CI_YML):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"(ghp_[A-Za-z0-9]{20,}|pypi-AgEI|github_pat_|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{20,})", text), path
        assert "TWINE_PASSWORD" not in text, "PyPI publish must use OIDC trusted publishing, not a token"
        assert "PYPI_API_TOKEN" not in text


def test_mcp_ci_workflow_checks_out_core_and_runs_tests() -> None:
    workflow = _load_yaml(CI_YML)
    jobs = workflow["jobs"]
    test_job = jobs.get("test")
    assert test_job, f"expected a test job, got {list(jobs)}"
    steps = test_job["steps"]
    checkouts = [step for step in steps if "actions/checkout" in str(step.get("uses", ""))]
    assert any(str((step.get("with") or {}).get("repository", "")) == "DrXOps/pentool-core" for step in checkouts)
    assert any(str((step.get("with") or {}).get("path", "")) == "pentool-core" for step in checkouts)
    runs = " ".join(str(step.get("run", "")) for step in steps)
    assert "pentool-core" in runs and "--no-deps" not in runs
    assert "pytest" in runs and "tests" in runs
    assert "ruff check" in runs
    matrix = (test_job.get("strategy") or {}).get("matrix", {})
    versions = [str(version) for version in matrix.get("python-version", [])]
    assert "3.10" in versions and "3.12" in versions, f"python matrix: {versions}"

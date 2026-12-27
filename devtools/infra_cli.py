"""Short uv commands for local infrastructure management."""

from __future__ import annotations

import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parent.parent
BASE_COMPOSE = ROOT / "infra/compose/docker-compose.yml"
DEV_OVERRIDE = ROOT / "infra/compose/dev/docker-compose.override.yml"
BASE_ENV = ROOT / "infra/compose/.env"
DEV_ENV = ROOT / "infra/compose/dev/.env"


def _exit_with_error(message: str) -> int:
    print(f"ERROR: {message}", file=sys.stderr)
    return 1


def _require_command(command: str, install_hint: str) -> bool:
    if shutil.which(command):
        return True
    print(
        f"ERROR: '{command}' is not available in PATH. {install_hint}",
        file=sys.stderr,
    )
    return False


def _validate_prerequisites() -> int:
    if not _require_command("docker", "Install Docker Engine or Docker Desktop first."):
        return 1

    version_check = subprocess.run(
        ["docker", "compose", "version"],
        check=False,
        capture_output=True,
        text=True,
    )
    if version_check.returncode != 0:
        return _exit_with_error(
            "Docker Compose v2 is required. Ensure `docker compose` works in your shell."
        )

    required_files = {
        BASE_COMPOSE: "Base compose file is missing.",
        DEV_OVERRIDE: "Dev override compose file is missing.",
        BASE_ENV: (
            "Missing infra/compose/.env. Copy infra/compose/.env.example to "
            "infra/compose/.env and adjust values."
        ),
        DEV_ENV: (
            "Missing infra/compose/dev/.env. Copy infra/compose/dev/.env.example to "
            "infra/compose/dev/.env and adjust values."
        ),
    }
    for file_path, hint in required_files.items():
        if not file_path.exists():
            return _exit_with_error(hint)

    return 0


def _compose_command(args: Sequence[str]) -> list[str]:
    return [
        "docker",
        "compose",
        "-f",
        str(BASE_COMPOSE),
        "-f",
        str(DEV_OVERRIDE),
        "--env-file",
        str(BASE_ENV),
        "--env-file",
        str(DEV_ENV),
        *args,
    ]


def _run_compose(args: Sequence[str]) -> int:
    validation_code = _validate_prerequisites()
    if validation_code != 0:
        return validation_code

    cmd = _compose_command(args)
    print(f"Running: {shlex.join(cmd)}")
    process = subprocess.run(cmd, check=False)
    return process.returncode


def infra_up() -> None:
    """Start PostgreSQL (pgvector) and Redis in detached mode."""
    code = _run_compose(["up", "-d", "--wait", "--remove-orphans"])
    if code == 0:
        ensure_script = ROOT / "scripts/ensure-integration-test-database.sh"
        if ensure_script.is_file():
            subprocess.run(["bash", str(ensure_script)], check=False)
    raise SystemExit(code)


def infra_down() -> None:
    """Stop infrastructure services without deleting volumes."""
    raise SystemExit(_run_compose(["down", "--remove-orphans"]))


def infra_restart() -> None:
    """Restart infrastructure by recreating services."""
    raise SystemExit(
        _run_compose(["down", "--remove-orphans"]) or _run_compose(["up", "-d", "--wait"])
    )


def infra_logs() -> None:
    """Stream infrastructure logs. Optional service names can be passed."""
    services = sys.argv[1:]
    raise SystemExit(_run_compose(["logs", "-f", "--tail", "200", *services]))


def infra_ps() -> None:
    """List running infrastructure services."""
    raise SystemExit(_run_compose(["ps"]))


def infra_reset() -> None:
    """Stop services and remove volumes."""
    raise SystemExit(_run_compose(["down", "--volumes", "--remove-orphans"]))

"""CLI configuration file management (~/.acmeeh-admin.json)."""

from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path

import click

CONFIG_PATH = Path.home() / ".acmeeh-admin.json"


def load_config() -> dict:
    """Load the CLI config file, returning empty dict if missing."""
    if not CONFIG_PATH.exists():
        return {}
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise click.ClickException(
            f"Cannot read the config file {CONFIG_PATH} ({exc}). "
            "Fix or delete it, then run 'acmeeh-admin login'."
        ) from exc
    if not isinstance(data, dict):
        raise click.ClickException(
            f"The config file {CONFIG_PATH} must contain a JSON object. "
            "Fix or delete it, then run 'acmeeh-admin login'."
        )
    return data


def save_config(data: dict) -> None:
    """Save the CLI config file."""
    # The file holds a bearer token: create it readable by the owner only,
    # and tighten a pre-existing file that was created with looser permissions.
    fd = os.open(CONFIG_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, indent=2) + "\n")
    with contextlib.suppress(OSError):  # no-op / unsupported on some platforms
        os.chmod(CONFIG_PATH, 0o600)


def get_server_url(cli_value: str | None) -> str | None:
    """Resolve server URL: CLI flag > env > config file."""
    import os

    if cli_value:
        return cli_value
    env = os.environ.get("ACMEEH_ADMIN_URL")
    if env:
        return env
    cfg = load_config()
    return cfg.get("server_url")


def get_token(cli_value: str | None) -> str | None:
    """Resolve token: CLI flag > env > config file."""
    import os

    if cli_value:
        return cli_value
    env = os.environ.get("ACMEEH_ADMIN_TOKEN")
    if env:
        return env
    cfg = load_config()
    return cfg.get("token")


def get_verify_ssl(cli_value: bool | None) -> bool:
    """Resolve verify_ssl: CLI flag > env > config file > default ``True``."""
    import os

    if cli_value is not None:
        return cli_value
    env = os.environ.get("ACMEEH_ADMIN_VERIFY_SSL")
    if env is not None:
        return env.lower() not in ("0", "false", "no")
    cfg = load_config()
    return cfg.get("verify_ssl", True)


def get_api_prefix(cli_value: str | None) -> str:
    """Resolve API prefix: CLI flag > env > config file > default ``/api``."""
    import os

    if cli_value is not None:
        return cli_value
    env = os.environ.get("ACMEEH_ADMIN_API_PREFIX")
    if env is not None:
        return env
    cfg = load_config()
    return cfg.get("api_prefix", "/api")

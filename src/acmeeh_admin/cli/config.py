"""CLI configuration file management (~/.acmeeh-admin.json)."""

from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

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
    try:
        fd = os.open(CONFIG_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, indent=2) + "\n")
    except OSError as exc:
        raise click.ClickException(
            f"Cannot write the config file {CONFIG_PATH} ({exc.strerror})."
        ) from exc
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


def _server_key(url: str) -> tuple[str, str, int | None, str]:
    """Return the parts of a server URL that identify the server."""
    try:
        parts = urlsplit(url.strip())
        scheme = parts.scheme.lower()
        port = parts.port or {"http": 80, "https": 443}.get(scheme)
    except ValueError:  # malformed host or port: compare the URL as written
        return "", url, None, ""
    return scheme, (parts.hostname or "").lower(), port, parts.path.rstrip("/")


def is_saved_server(server_url: str | None, cfg: dict) -> bool:
    """Whether the saved settings of *cfg* may be used with *server_url*."""
    saved = cfg.get("server_url")
    if not saved or not server_url:
        return True
    return _server_key(saved) == _server_key(server_url)


def get_token(cli_value: str | None, server_url: str | None = None) -> str | None:
    """Resolve token: CLI flag > env > config file.

    The saved token is only returned for the server it was obtained from.
    """
    import os

    if cli_value:
        return cli_value
    env = os.environ.get("ACMEEH_ADMIN_TOKEN")
    if env:
        return env
    cfg = load_config()
    token = cfg.get("token")
    if token and not is_saved_server(server_url, cfg):
        click.echo(
            f"Warning: the saved token belongs to {cfg['server_url']} and was not "
            f"sent to {server_url}. Run 'acmeeh-admin login' or pass --token.",
            err=True,
        )
        return None
    return token


def get_verify_ssl(cli_value: bool | None, server_url: str | None = None) -> bool:
    """Resolve verify_ssl: CLI flag > env > config file > default ``True``.

    A saved value only applies to the server it was saved for.
    """
    import os

    if cli_value is not None:
        return cli_value
    env = os.environ.get("ACMEEH_ADMIN_VERIFY_SSL")
    if env is not None:
        return env.lower() not in ("0", "false", "no")
    cfg = load_config()
    if not is_saved_server(server_url, cfg):
        return True
    return cfg.get("verify_ssl", True)


def get_api_prefix(cli_value: str | None, server_url: str | None = None) -> str:
    """Resolve API prefix: CLI flag > env > config file > default ``/api``.

    A saved value only applies to the server it was saved for.
    """
    import os

    if cli_value is not None:
        return cli_value
    env = os.environ.get("ACMEEH_ADMIN_API_PREFIX")
    if env is not None:
        return env
    cfg = load_config()
    if not is_saved_server(server_url, cfg):
        return "/api"
    return cfg.get("api_prefix", "/api")

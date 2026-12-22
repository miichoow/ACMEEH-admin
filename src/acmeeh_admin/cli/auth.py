"""Login/logout CLI commands."""

from __future__ import annotations

import sys

import click

from acmeeh_admin.cli._helpers import handle_errors, pass_client
from acmeeh_admin.cli.config import (
    get_api_prefix,
    get_server_url,
    get_verify_ssl,
    load_config,
    save_config,
)
from acmeeh_admin.client import AcmeehAdminClient
from acmeeh_admin.exceptions import (
    AcmeehAdminError,
    AcmeehAuthenticationError,
    AcmeehConnectionError,
)


@click.command()
@click.pass_context
def login(ctx):
    """Authenticate and save the token locally."""
    server_url = get_server_url(ctx.obj.get("server"))
    if not server_url:
        server_url = click.prompt("Server URL")

    username = click.prompt("Username")
    password = click.prompt("Password", hide_input=True)

    api_prefix = get_api_prefix(ctx.obj.get("api_prefix"), server_url)
    # --no-verify-ssl wins; otherwise honour ACMEEH_ADMIN_VERIFY_SSL / the saved config.
    verify_ssl = get_verify_ssl(
        False if ctx.obj.get("verify_ssl") is False else None, server_url
    )
    client = AcmeehAdminClient(
        server_url,
        verify_ssl=verify_ssl,
        api_prefix=api_prefix,
    )

    try:
        result = client.login(username, password)
    except AcmeehConnectionError as exc:
        click.echo(f"Connection error: {exc.detail}", err=True)
        sys.exit(1)
    except AcmeehAdminError as exc:
        click.echo(f"Login failed [{exc.status_code}]: {exc.detail}", err=True)
        sys.exit(1)

    cfg = load_config()
    cfg["server_url"] = server_url
    cfg["token"] = result["token"]
    cfg["api_prefix"] = api_prefix
    cfg["verify_ssl"] = verify_ssl
    save_config(cfg)

    user = result.get("user")
    if isinstance(user, dict):
        username = user.get("username", username)
    click.echo(f"Logged in as {username}")


@click.command()
@handle_errors
@pass_client
def logout(client: AcmeehAdminClient):
    """Revoke the current token and clear saved credentials."""
    if not client.token:
        click.echo("Not logged in: there is no token to revoke.")
        return
    used_token = client.token
    try:
        client.logout()
        message = "Logged out."
    except AcmeehAuthenticationError as exc:
        if exc.status_code != 401:
            raise
        # The server no longer accepts the token (expired, revoked, or invalidated
        # by a password change): nothing to revoke, but still drop the local copy.
        message = f"Token was already invalid on the server ({exc.detail}); cleared local token."
    cfg = load_config()
    # Another token (--token / ACMEEH_ADMIN_TOKEN) may have been revoked: the
    # saved one is still valid on the server and must not be forgotten.
    if cfg.get("token") == used_token:
        cfg.pop("token", None)
        save_config(cfg)
    elif "token" in cfg:
        message += " The saved token was not the one used, so it was kept."
    click.echo(message)

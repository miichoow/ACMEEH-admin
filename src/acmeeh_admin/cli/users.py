"""Users CLI commands."""

from __future__ import annotations

import sys
from typing import Any

import click

from acmeeh_admin.cli._helpers import (
    get_format,
    handle_errors,
    page_options,
    pass_client,
    yes_option,
)
from acmeeh_admin.cli.config import load_config, save_config
from acmeeh_admin.cli.output import output
from acmeeh_admin.client import AcmeehAdminClient


def _forget_saved_token(client: AcmeehAdminClient) -> None:
    """Remove the saved token if it is the one *client* uses.

    The server refuses it already, so failing to remove it is not an error.
    """
    try:
        cfg = load_config()
        if cfg.get("token") and cfg.get("token") == client.token:
            cfg.pop("token", None)
            save_config(cfg)
    except click.ClickException as exc:
        click.echo(f"Warning: {exc.format_message()}", err=True)


@click.group()
def users():
    """Manage admin users."""


@users.command("list")
@page_options
@handle_errors
@pass_client
@click.pass_context
def list_users(ctx, client: AcmeehAdminClient, page: dict[str, Any], fetch_all: bool):
    """List admin users, all of them without --limit and --offset."""
    method = client.users.list_all if fetch_all else client.users.list
    data = method(**page)
    output(
        data, get_format(ctx), columns=["id", "username", "email", "role", "enabled"]
    )


@users.command()
@click.argument("username")
@click.argument("email")
@click.option("--role", default="auditor", help="Role: admin or auditor")
@handle_errors
@pass_client
@click.pass_context
def create(ctx, client: AcmeehAdminClient, username: str, email: str, role: str):
    """Create a new admin user."""
    data = client.users.create(username, email, role)
    output(data, get_format(ctx))


@users.command()
@click.argument("user_id", metavar="USER")
@handle_errors
@pass_client
@click.pass_context
def get(ctx, client: AcmeehAdminClient, user_id: str):
    """Get a specific admin user."""
    user_id = client.resolve.user(user_id)
    data = client.users.get(user_id)
    output(data, get_format(ctx))


@users.command()
@click.argument("user_id", metavar="USER")
@click.option("--enabled/--disabled", default=None, help="Enable or disable the user")
@click.option("--role", default=None, help="New role: admin or auditor")
@click.option("--email", default=None, help="New e-mail address")
@handle_errors
@pass_client
@click.pass_context
def update(
    ctx,
    client: AcmeehAdminClient,
    user_id: str,
    enabled: bool | None,
    role: str | None,
    email: str | None,
):
    """Update an admin user."""
    kwargs: dict[str, object] = {}
    if enabled is not None:
        kwargs["enabled"] = enabled
    if role is not None:
        kwargs["role"] = role
    if email is not None:
        kwargs["email"] = email
    if not kwargs:
        raise click.UsageError(
            "Nothing to update: pass --enabled/--disabled, --role or --email."
        )
    user_id = client.resolve.user(user_id)
    data = client.users.update(user_id, **kwargs)
    output(data, get_format(ctx))
    if email is not None and data.get("email") != email:
        # ACMEEH up to 2.5.0 ignores the field and answers with the user as it was.
        click.echo(
            "Error: the server did not change the e-mail address; "
            "it needs an ACMEEH newer than 2.5.0.",
            err=True,
        )
        sys.exit(1)


@users.command()
@click.argument("user_id", metavar="USER")
@yes_option
@handle_errors
@pass_client
def delete(client: AcmeehAdminClient, user_id: str, yes: bool):
    """Delete an admin user."""
    user_id = client.resolve.user(user_id)
    if not yes:
        click.confirm(
            "Are you sure you want to delete this user?", abort=True, err=True
        )
    client.users.delete(user_id)
    click.echo("User deleted.")


@users.command("revoke-sessions")
@click.argument("user_id", metavar="USER")
@handle_errors
@pass_client
@click.pass_context
def revoke_sessions(ctx, client: AcmeehAdminClient, user_id: str):
    """Invalidate every token of a user, who can still log in again."""
    user_id = client.resolve.user(user_id)
    # Asked first: afterwards the token may no longer work.
    own = client.users.me()["id"] == user_id.lower()
    data = client.users.revoke_sessions(user_id)
    output(data, get_format(ctx))
    if own:
        _forget_saved_token(client)
        click.echo(
            "Note: these were your own sessions. Run 'acmeeh-admin login' again.",
            err=True,
        )


@users.command()
@handle_errors
@pass_client
@click.pass_context
def me(ctx, client: AcmeehAdminClient):
    """Get current user profile."""
    data = client.users.me()
    output(data, get_format(ctx))


@users.command("reset-password")
@click.argument("user_id", metavar="[USER]", required=False)
@handle_errors
@pass_client
@click.pass_context
def reset_password(ctx, client: AcmeehAdminClient, user_id: str | None):
    """Reset the password of USER, or your own without USER.

    The server invalidates every token of the user. After resetting your own
    password, log in again with the new one.
    """
    if user_id is None:
        data = client.users.reset_password()
    else:
        user_id = client.resolve.user(user_id)
        # Asked first: afterwards the token may no longer work.
        own = client.users.me()["id"] == user_id.lower()
        data = client.users.reset_password(user_id)
        if not own:
            output(data, get_format(ctx))
            return
    output(data, get_format(ctx))
    _forget_saved_token(client)
    click.echo(
        "Note: all tokens were invalidated by the password change. "
        "Run 'acmeeh-admin login' with the new password.",
        err=True,
    )

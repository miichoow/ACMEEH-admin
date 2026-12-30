"""Admin login lockouts CLI commands."""

from __future__ import annotations

from typing import Any

import click

from acmeeh_admin.cli._helpers import (
    get_format,
    handle_errors,
    page_options,
    pass_client,
)
from acmeeh_admin.cli.output import output
from acmeeh_admin.client import AcmeehAdminClient


@click.group()
def lockouts():
    """Admin logins blocked after too many failures."""


@lockouts.command("list")
@page_options
@handle_errors
@pass_client
@click.pass_context
def list_lockouts(
    ctx, client: AcmeehAdminClient, page: dict[str, Any], fetch_all: bool
):
    """List the login lockouts in force."""
    method = client.lockouts.list_all if fetch_all else client.lockouts.list
    data = method(**page)
    # The key is what "clear" needs: a cut one would be useless.
    output(data, get_format(ctx), columns=["key", "remaining_seconds"], full=["key"])


@lockouts.command()
@click.argument("key")
@handle_errors
@pass_client
def clear(client: AcmeehAdminClient, key: str):
    """Lift a lockout. KEY is <IP address>:<username>, as shown by the list."""
    client.lockouts.clear(key)
    click.echo("Lockout lifted.")

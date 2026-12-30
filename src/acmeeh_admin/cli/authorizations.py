"""ACME authorizations CLI commands."""

from __future__ import annotations

import click

from acmeeh_admin.cli._helpers import (
    authorization_row,
    description_option,
    get_format,
    given,
    handle_errors,
    pass_client,
    yes_option,
)
from acmeeh_admin.cli.output import output
from acmeeh_admin.client import AcmeehAdminClient


@click.group()
def authorizations():
    """Deactivate ACME authorizations."""


@authorizations.command()
@click.argument("authorization_id", metavar="AUTHORIZATION")
@description_option
@yes_option
@handle_errors
@pass_client
@click.pass_context
def deactivate(
    ctx,
    client: AcmeehAdminClient,
    authorization_id: str,
    description: str | None,
    yes: bool,
):
    """Deactivate a pending or valid authorization."""
    if not yes:
        click.confirm(
            "Deactivate this authorization? This cannot be undone; "
            "certificates already issued stay valid.",
            abort=True,
            err=True,
        )
    data = client.authorizations.deactivate(
        authorization_id, **given(description=description)
    )
    fmt = get_format(ctx)
    output(authorization_row(data) if fmt == "table" else data, fmt)

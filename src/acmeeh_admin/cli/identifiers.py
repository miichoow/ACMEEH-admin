"""Allowed identifiers CLI commands."""

from __future__ import annotations

import click

from acmeeh_admin.cli._helpers import (
    AccountGroup,
    description_option,
    get_format,
    given,
    handle_errors,
    pass_client,
    yes_option,
)
from acmeeh_admin.cli.output import output
from acmeeh_admin.client import AcmeehAdminClient


@click.group(cls=AccountGroup)
def identifiers():
    """Manage allowed identifiers."""


@identifiers.command("list")
@handle_errors
@pass_client
@click.pass_context
def list_identifiers(ctx, client: AcmeehAdminClient):
    """List all allowed identifiers."""
    data = client.identifiers.list()
    output(
        data,
        get_format(ctx),
        columns=["id", "identifier_type", "identifier_value", "account_ids"],
    )


@identifiers.command()
@click.argument("identifier_type")
@click.argument("value")
@description_option
@handle_errors
@pass_client
@click.pass_context
def create(
    ctx,
    client: AcmeehAdminClient,
    identifier_type: str,
    value: str,
    description: str | None,
):
    """Create a new allowed identifier (type: dns or ip)."""
    data = client.identifiers.create(
        identifier_type, value, **given(description=description)
    )
    output(data, get_format(ctx))


@identifiers.command()
@click.argument("identifier_id", metavar="IDENTIFIER")
@handle_errors
@pass_client
@click.pass_context
def get(ctx, client: AcmeehAdminClient, identifier_id: str):
    """Get an allowed identifier."""
    identifier_id = client.resolve.identifier(identifier_id)
    data = client.identifiers.get(identifier_id)
    output(data, get_format(ctx))


@identifiers.command()
@click.argument("identifier_id", metavar="IDENTIFIER")
@yes_option
@description_option
@handle_errors
@pass_client
def delete(
    client: AcmeehAdminClient, identifier_id: str, description: str | None, yes: bool
):
    """Delete an allowed identifier."""
    identifier_id = client.resolve.identifier(identifier_id)
    if not yes:
        click.confirm("Are you sure?", abort=True, err=True)
    client.identifiers.delete(identifier_id, **given(description=description))
    click.echo("Identifier deleted.")


@identifiers.command("add-account")
@click.argument("identifier_id", metavar="IDENTIFIER")
@click.argument("account_id", metavar="ACCOUNT")
@description_option
@handle_errors
@pass_client
def add_account(
    client: AcmeehAdminClient,
    identifier_id: str,
    account_id: str,
    description: str | None,
):
    """Associate an identifier with an ACME account."""
    identifier_id = client.resolve.identifier(identifier_id)
    account_id = client.resolve.account(account_id)
    client.identifiers.add_account(
        identifier_id, account_id, **given(description=description)
    )
    click.echo("Account associated.")


@identifiers.command("remove-account")
@click.argument("identifier_id", metavar="IDENTIFIER")
@click.argument("account_id", metavar="ACCOUNT")
@description_option
@handle_errors
@pass_client
def remove_account(
    client: AcmeehAdminClient,
    identifier_id: str,
    account_id: str,
    description: str | None,
):
    """Remove an identifier-account association."""
    identifier_id = client.resolve.identifier(identifier_id)
    account_id = client.resolve.account(account_id)
    client.identifiers.remove_account(
        identifier_id, account_id, **given(description=description)
    )
    click.echo("Account removed.")


@identifiers.command("list-for-account")
@click.argument("account_id", metavar="ACCOUNT")
@handle_errors
@pass_client
@click.pass_context
def list_for_account(ctx, client: AcmeehAdminClient, account_id: str):
    """List allowed identifiers for an ACME account."""
    account_id = client.resolve.account(account_id)
    data = client.identifiers.list_for_account(account_id)
    output(
        data,
        get_format(ctx),
        columns=["id", "identifier_type", "identifier_value", "created_at"],
    )

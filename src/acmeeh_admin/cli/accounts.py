"""ACME accounts CLI commands."""

from __future__ import annotations

import sys
from typing import Any

import click

from acmeeh_admin.cli._helpers import (
    AccountGroup,
    authorization_row,
    description_option,
    get_format,
    given,
    handle_errors,
    page_options,
    pass_client,
    yes_option,
)
from acmeeh_admin.cli.output import display, output
from acmeeh_admin.client import AcmeehAdminClient


@click.group(cls=AccountGroup)
def accounts():
    """Manage ACME accounts."""


@accounts.command("list")
@click.option(
    "--status",
    type=click.Choice(["valid", "deactivated", "revoked"]),
    default=None,
    help="Filter by account status",
)
@click.option(
    "--eab-only", is_flag=True, default=False, help="Only accounts bound via EAB"
)
@click.option("--eab-kid", default=None, help="Filter by EAB key identifier")
@click.option("--contact", default=None, help="Filter by contact URI substring")
@click.option(
    "--created-before", default=None, help="ISO 8601 upper bound on created_at"
)
@click.option(
    "--created-after", default=None, help="ISO 8601 lower bound on created_at"
)
@click.option("--limit", type=int, default=None, help="Max results per page")
@click.option("--offset", type=int, default=None, help="Offset for pagination")
@click.option("--all", "fetch_all", is_flag=True, help="Fetch every page")
@handle_errors
@pass_client
@click.pass_context
def list_accounts(
    ctx,
    client: AcmeehAdminClient,
    status: str | None,
    eab_only: bool,
    eab_kid: str | None,
    contact: str | None,
    created_before: str | None,
    created_after: str | None,
    limit: int | None,
    offset: int | None,
    fetch_all: bool,
):
    """List ACME accounts."""
    if fetch_all:
        if offset is not None:
            raise click.UsageError("--offset cannot be combined with --all.")
        data = client.accounts.list_all(
            status=status,
            eab_only=eab_only or None,
            eab_kid=eab_kid,
            contact=contact,
            created_before=created_before,
            created_after=created_after,
            limit=limit,
        )
    else:
        data = client.accounts.list(
            status=status,
            eab_only=eab_only or None,
            eab_kid=eab_kid,
            contact=contact,
            created_before=created_before,
            created_after=created_after,
            limit=limit,
            offset=offset,
        )
    output(
        data,
        get_format(ctx),
        columns=["id", "status", "eab_kid", "jwk_thumbprint", "created_at"],
    )


@accounts.command()
@click.argument("account_id", metavar="ACCOUNT")
@handle_errors
@pass_client
@click.pass_context
def get(ctx, client: AcmeehAdminClient, account_id: str):
    """Get an ACME account."""
    account_id = client.resolve.account(account_id)
    data = client.accounts.get(account_id)
    output(data, get_format(ctx))


@accounts.command()
@click.argument("account_id", metavar="ACCOUNT")
@click.option(
    "--status",
    type=click.Choice(
        ["pending", "valid", "invalid", "deactivated", "expired", "revoked"]
    ),
    default=None,
    help="Filter by authorization status",
)
@page_options
@handle_errors
@pass_client
@click.pass_context
def authorizations(
    ctx,
    client: AcmeehAdminClient,
    account_id: str,
    status: str | None,
    page: dict[str, Any],
    fetch_all: bool,
):
    """List the authorizations of an ACME account."""
    account_id = client.resolve.account(account_id)
    resource = client.accounts
    method = (
        resource.list_all_authorizations if fetch_all else resource.list_authorizations
    )
    data = method(account_id, **given(status=status), **page)
    fmt = get_format(ctx)
    output(
        [authorization_row(a) for a in data] if fmt == "table" else data,
        fmt,
        columns=["id", "identifier", "status", "expires", "created_at"],
    )


@accounts.command("check-identifier")
@click.argument("account_id", metavar="ACCOUNT")
@click.argument("value", metavar="NAME")
@click.option(
    "--type",
    "identifier_type",
    type=click.Choice(["dns", "ip"]),
    default=None,
    help="Type of NAME (default: worked out by the server)",
)
@handle_errors
@pass_client
@click.pass_context
def check_identifier(
    ctx,
    client: AcmeehAdminClient,
    account_id: str,
    value: str,
    identifier_type: str | None,
):
    """Tell whether ACCOUNT may order a certificate for NAME, and if not, why.

    NAME is a domain, a wildcard or an IP address. Exits with code 1 when it is
    refused.
    """
    account_id = client.resolve.account(account_id)
    data = client.accounts.check_identifier(
        account_id, value, **given(type=identifier_type)
    )
    if get_format(ctx) == "json":
        output(data, "json")
    else:
        click.echo(
            f"{display(data['identifier']['value'])}: "
            + ("allowed" if data["allowed"] else "refused")
        )
        for problem in data["problems"]:
            click.echo(f"  {problem['rule']}: {display(problem['detail'])}")
    if not data["allowed"]:
        sys.exit(1)


@accounts.command("set-contacts")
@click.argument("account_id", metavar="ACCOUNT")
@click.argument("contacts", metavar="[CONTACT]...", nargs=-1)
@click.option("--clear", is_flag=True, help="Remove every contact")
@description_option
@handle_errors
@pass_client
@click.pass_context
def set_contacts(
    ctx,
    client: AcmeehAdminClient,
    account_id: str,
    contacts: tuple[str, ...],
    clear: bool,
    description: str | None,
):
    """Replace every contact of an ACME account.

    CONTACT is a URI such as mailto:ops@example.com.
    """
    if clear == bool(contacts):
        raise click.UsageError("Give the new contacts, or --clear to remove them all.")
    account_id = client.resolve.account(account_id)
    data = client.accounts.set_contacts(
        account_id, list(contacts), **given(description=description)
    )
    output(data, get_format(ctx))


@accounts.command()
@click.argument("account_id", metavar="ACCOUNT")
@click.option("--reason", default=None, help="Reason sent to the server's security log")
@description_option
@yes_option
@handle_errors
@pass_client
@click.pass_context
def revoke(
    ctx,
    client: AcmeehAdminClient,
    account_id: str,
    reason: str | None,
    description: str | None,
    yes: bool,
):
    """Revoke an ACME account."""
    account_id = client.resolve.account(account_id)
    if not yes:
        click.confirm(
            "Revoke this account? This cannot be undone; its certificates stay valid.",
            abort=True,
            err=True,
        )
    data = client.accounts.revoke(
        account_id, **given(reason=reason, description=description)
    )
    output(data, get_format(ctx))

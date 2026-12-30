"""EAB credentials CLI commands."""

from __future__ import annotations

from typing import Any

import click

from acmeeh_admin.cli._helpers import (
    description_option,
    get_format,
    given,
    handle_errors,
    page_options,
    pass_client,
)
from acmeeh_admin.cli.output import output
from acmeeh_admin.client import AcmeehAdminClient


class _MaxAccounts(click.ParamType):
    """A positive number, ``unlimited`` and, when allowed, ``default``."""

    name = "N|unlimited"

    def __init__(self, allow_default: bool = False) -> None:
        self._words = ("unlimited", "default") if allow_default else ("unlimited",)

    def convert(self, value, param, ctx):
        if isinstance(value, int) or value in self._words:
            return value
        if value.isascii() and value.isdigit() and int(value) >= 1:
            return int(value)
        self.fail(
            f"must be a positive number or one of: {', '.join(self._words)}", param, ctx
        )


def _table_row(cred: dict) -> dict:
    """Return *cred* with its limit and accounts (active/created) in readable form."""
    if "accounts_registered" not in cred:  # server without account limits
        return {**cred, "max_accounts": None}
    limit = cred["effective_max_accounts"]
    return {
        **cred,
        "max_accounts": "unlimited" if limit is None else limit,
        "accounts": f"{cred['active_accounts']}/{cred['accounts_registered']}",
    }


@click.group()
def eab():
    """Manage EAB credentials."""


@eab.command("list")
@click.option("--kid", default=None, help="Filter by kid (exact match)")
@click.option("--label", default=None, help="Filter by part of the label")
@click.option(
    "--revoked/--not-revoked", default=None, help="Only revoked ones, or only others"
)
@page_options
@handle_errors
@pass_client
@click.pass_context
def list_eab(
    ctx,
    client: AcmeehAdminClient,
    kid: str | None,
    label: str | None,
    revoked: bool | None,
    page: dict[str, Any],
    fetch_all: bool,
):
    """List EAB credentials, all of them without --limit and --offset."""
    method = client.eab.list_all if fetch_all else client.eab.list
    data = method(**given(kid=kid, label=label, revoked=revoked), **page)
    fmt = get_format(ctx)
    output(
        [_table_row(c) for c in data] if fmt == "table" else data,
        fmt,
        columns=[
            "id",
            "kid",
            "label",
            "revoked",
            "max_accounts",
            "accounts",
            "created_at",
        ],
    )


@eab.command()
@click.argument("kid")
@click.option("--label", default="", help="Human-readable label")
@click.option(
    "--max-accounts",
    type=_MaxAccounts(),
    default=None,
    help="How many accounts may be created with it (default: server setting)",
)
@description_option
@handle_errors
@pass_client
@click.pass_context
def create(
    ctx,
    client: AcmeehAdminClient,
    kid: str,
    label: str,
    max_accounts: int | str | None,
    description: str | None,
):
    """Create an EAB credential."""
    data = client.eab.create(
        kid, label, **given(max_accounts=max_accounts, description=description)
    )
    # account_id is only populated once an ACME account consumes the credential.
    if isinstance(data, dict):
        data.pop("account_id", None)
    output(data, get_format(ctx))


@eab.command()
@click.argument("cred_id", metavar="EAB")
@handle_errors
@pass_client
@click.pass_context
def get(ctx, client: AcmeehAdminClient, cred_id: str):
    """Get a specific EAB credential."""
    cred_id = client.resolve.eab(cred_id)
    data = client.eab.get(cred_id)
    output(data, get_format(ctx))


@eab.command()
@click.argument("cred_id", metavar="EAB")
@description_option
@handle_errors
@pass_client
@click.pass_context
def revoke(ctx, client: AcmeehAdminClient, cred_id: str, description: str | None):
    """Revoke an EAB credential and every account created with it."""
    cred_id = client.resolve.eab(cred_id)
    data = client.eab.revoke(cred_id, **given(description=description))
    output(data, get_format(ctx))


@eab.command("rotate-hmac")
@click.argument("cred_id", metavar="EAB")
@description_option
@handle_errors
@pass_client
@click.pass_context
def rotate_hmac(ctx, client: AcmeehAdminClient, cred_id: str, description: str | None):
    """Replace the HMAC key. The new key is shown only once."""
    cred_id = client.resolve.eab(cred_id)
    data = client.eab.rotate_hmac(cred_id, **given(description=description))
    output(data, get_format(ctx))
    click.echo(
        "Existing accounts keep working. After a leak, also check them with "
        f"'accounts list --eab-kid {data['kid']}', revoke the unknown ones with "
        "'accounts revoke' and their certificates with 'certificates bulk-revoke'.",
        err=True,
    )


@eab.command("set-policy")
@click.argument("cred_id", metavar="EAB")
@click.option(
    "--max-accounts",
    type=_MaxAccounts(allow_default=True),
    required=True,
    help="Positive number, 'unlimited', or 'default' for the server setting",
)
@description_option
@handle_errors
@pass_client
@click.pass_context
def set_policy(
    ctx,
    client: AcmeehAdminClient,
    cred_id: str,
    max_accounts: int | str,
    description: str | None,
):
    """Set how many accounts may be created. Never revokes an account."""
    cred_id = client.resolve.eab(cred_id)
    data = client.eab.set_max_accounts(
        cred_id,
        None if max_accounts == "default" else max_accounts,
        **given(description=description),
    )
    output(data, get_format(ctx))
    limit, active = data["effective_max_accounts"], data["active_accounts"]
    if limit is not None and active > limit:
        click.echo(
            f"Warning: {active} active accounts for a limit of {limit}; "
            "use 'accounts revoke' if some must stop.",
            err=True,
        )
    if data["accounts_registered"] and data["remaining_accounts"] != 0:
        click.echo(
            "Warning: every copy of the HMAC key can create accounts again. "
            f"Unless all of them are trusted, run 'eab rotate-hmac {cred_id}'.",
            err=True,
        )


@eab.command("set-label")
@click.argument("cred_id", metavar="EAB")
@click.argument("label")
@description_option
@handle_errors
@pass_client
@click.pass_context
def set_label(
    ctx, client: AcmeehAdminClient, cred_id: str, label: str, description: str | None
):
    """Change the label. An empty LABEL ("") removes it."""
    cred_id = client.resolve.eab(cred_id)
    data = client.eab.set_label(cred_id, label, **given(description=description))
    output(data, get_format(ctx))


# -- EAB ↔ identifier linkage --


@eab.command("add-identifier")
@click.argument("eab_id", metavar="EAB")
@click.argument("identifier_id", metavar="IDENTIFIER")
@description_option
@handle_errors
@pass_client
@click.pass_context
def add_identifier(
    ctx,
    client: AcmeehAdminClient,
    eab_id: str,
    identifier_id: str,
    description: str | None,
):
    """Link an allowed identifier to an EAB credential."""
    eab_id = client.resolve.eab(eab_id)
    identifier_id = client.resolve.identifier(identifier_id)
    client.eab.add_identifier(eab_id, identifier_id, **given(description=description))
    click.echo("OK")


@eab.command("remove-identifier")
@click.argument("eab_id", metavar="EAB")
@click.argument("identifier_id", metavar="IDENTIFIER")
@description_option
@handle_errors
@pass_client
@click.pass_context
def remove_identifier(
    ctx,
    client: AcmeehAdminClient,
    eab_id: str,
    identifier_id: str,
    description: str | None,
):
    """Unlink an allowed identifier from an EAB credential."""
    eab_id = client.resolve.eab(eab_id)
    identifier_id = client.resolve.identifier(identifier_id)
    client.eab.remove_identifier(
        eab_id, identifier_id, **given(description=description)
    )
    click.echo("OK")


@eab.command("list-identifiers")
@click.argument("eab_id", metavar="EAB")
@page_options
@handle_errors
@pass_client
@click.pass_context
def list_identifiers(
    ctx, client: AcmeehAdminClient, eab_id: str, page: dict[str, Any], fetch_all: bool
):
    """List allowed identifiers linked to an EAB credential."""
    eab_id = client.resolve.eab(eab_id)
    resource = client.eab
    method = resource.list_all_identifiers if fetch_all else resource.list_identifiers
    data = method(eab_id, **page)
    output(
        data,
        get_format(ctx),
        columns=["id", "identifier_type", "identifier_value", "created_at"],
    )


# -- EAB ↔ CSR profile linkage --


@eab.command("assign-profile")
@click.argument("eab_id", metavar="EAB")
@click.argument("profile_id", metavar="PROFILE")
@handle_errors
@pass_client
@click.pass_context
def assign_profile(ctx, client: AcmeehAdminClient, eab_id: str, profile_id: str):
    """Assign a CSR profile to an EAB credential."""
    eab_id = client.resolve.eab(eab_id)
    profile_id = client.resolve.profile(profile_id)
    client.eab.assign_csr_profile(eab_id, profile_id)
    click.echo("OK")


@eab.command("unassign-profile")
@click.argument("eab_id", metavar="EAB")
@handle_errors
@pass_client
@click.pass_context
def unassign_profile(ctx, client: AcmeehAdminClient, eab_id: str):
    """Remove the CSR profile assignment from an EAB credential."""
    eab_id = client.resolve.eab(eab_id)
    profile = client.eab.get_csr_profile(eab_id)
    if profile is None:
        click.echo("No CSR profile assigned to this EAB credential.")
        return
    client.eab.unassign_csr_profile(eab_id, profile["id"])
    click.echo("OK")


@eab.command("get-profile")
@click.argument("eab_id", metavar="EAB")
@handle_errors
@pass_client
@click.pass_context
def get_profile(ctx, client: AcmeehAdminClient, eab_id: str):
    """Get the CSR profile assigned to an EAB credential."""
    eab_id = client.resolve.eab(eab_id)
    data = client.eab.get_csr_profile(eab_id)
    if data is None and get_format(ctx) != "json":
        click.echo("No CSR profile assigned.")
    else:
        output(data, get_format(ctx))

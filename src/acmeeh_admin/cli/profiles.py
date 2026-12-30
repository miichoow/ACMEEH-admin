"""CSR profiles CLI commands."""

from __future__ import annotations

from typing import Any

import click

from acmeeh_admin.cli._helpers import (
    AccountGroup,
    get_format,
    handle_errors,
    json_object,
    page_options,
    pass_client,
    yes_option,
)
from acmeeh_admin.cli.output import output
from acmeeh_admin.client import AcmeehAdminClient


@click.group(cls=AccountGroup)
def profiles():
    """Manage CSR profiles."""


@profiles.command("list")
@page_options
@handle_errors
@pass_client
@click.pass_context
def list_profiles(
    ctx, client: AcmeehAdminClient, page: dict[str, Any], fetch_all: bool
):
    """List CSR profiles, all of them without --limit and --offset."""
    method = client.profiles.list_all if fetch_all else client.profiles.list
    data = method(**page)
    output(data, get_format(ctx), columns=["id", "name", "description", "created_at"])


@profiles.command()
@click.argument("name")
@click.argument("profile_data_json", callback=json_object)
@click.option("--description", default="", help="Profile description")
@handle_errors
@pass_client
@click.pass_context
def create(
    ctx,
    client: AcmeehAdminClient,
    name: str,
    profile_data_json: dict[str, Any],
    description: str,
):
    """Create a CSR profile. PROFILE_DATA_JSON is a JSON string."""
    data = client.profiles.create(name, profile_data_json, description)
    output(data, get_format(ctx))


@profiles.command()
@click.argument("profile_id", metavar="PROFILE")
@handle_errors
@pass_client
@click.pass_context
def get(ctx, client: AcmeehAdminClient, profile_id: str):
    """Get a specific CSR profile."""
    profile_id = client.resolve.profile(profile_id)
    data = client.profiles.get(profile_id)
    output(data, get_format(ctx))


@profiles.command()
@click.argument("profile_id", metavar="PROFILE")
@click.argument("name")
@click.argument("profile_data_json", callback=json_object)
@click.option(
    "--description",
    default=None,
    help="Profile description (default: keep the current one)",
)
@handle_errors
@pass_client
@click.pass_context
def update(
    ctx,
    client: AcmeehAdminClient,
    profile_id: str,
    name: str,
    profile_data_json: dict[str, Any],
    description: str | None,
):
    """Update a CSR profile (full replacement of name and data)."""
    profile_id = client.resolve.profile(profile_id)
    if description is None:
        # The API replaces the whole profile: resend the current description
        # instead of silently clearing it.
        description = client.profiles.get(profile_id).get("description") or ""
    data = client.profiles.update(profile_id, name, profile_data_json, description)
    output(data, get_format(ctx))


@profiles.command()
@click.argument("profile_id", metavar="PROFILE")
@yes_option
@handle_errors
@pass_client
def delete(client: AcmeehAdminClient, profile_id: str, yes: bool):
    """Delete a CSR profile."""
    profile_id = client.resolve.profile(profile_id)
    if not yes:
        click.confirm("Are you sure?", abort=True, err=True)
    client.profiles.delete(profile_id)
    click.echo("Profile deleted.")


@profiles.command()
@click.argument("profile_id", metavar="PROFILE")
@click.argument("csr_b64")
@handle_errors
@pass_client
@click.pass_context
def validate(ctx, client: AcmeehAdminClient, profile_id: str, csr_b64: str):
    """Validate a CSR against a profile (dry run)."""
    profile_id = client.resolve.profile(profile_id)
    data = client.profiles.validate(profile_id, csr_b64)
    output(data, get_format(ctx))


@profiles.command("assign-account")
@click.argument("profile_id", metavar="PROFILE")
@click.argument("account_id", metavar="ACCOUNT")
@handle_errors
@pass_client
def assign_account(client: AcmeehAdminClient, profile_id: str, account_id: str):
    """Assign a CSR profile to an ACME account."""
    profile_id = client.resolve.profile(profile_id)
    account_id = client.resolve.account(account_id)
    client.profiles.assign_account(profile_id, account_id)
    click.echo("Profile assigned.")


@profiles.command("unassign-account")
@click.argument("profile_id", metavar="PROFILE")
@click.argument("account_id", metavar="ACCOUNT")
@handle_errors
@pass_client
def unassign_account(client: AcmeehAdminClient, profile_id: str, account_id: str):
    """Remove a CSR profile assignment from an account."""
    profile_id = client.resolve.profile(profile_id)
    account_id = client.resolve.account(account_id)
    client.profiles.unassign_account(profile_id, account_id)
    click.echo("Profile unassigned.")


@profiles.command("get-for-account")
@click.argument("account_id", metavar="ACCOUNT")
@handle_errors
@pass_client
@click.pass_context
def get_for_account(ctx, client: AcmeehAdminClient, account_id: str):
    """Get the CSR profile assigned to an ACME account."""
    account_id = client.resolve.account(account_id)
    data = client.profiles.get_for_account(account_id)
    if data is None and get_format(ctx) != "json":
        click.echo("No profile assigned.")
    else:
        output(data, get_format(ctx))

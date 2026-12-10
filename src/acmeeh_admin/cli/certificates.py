"""Certificates CLI commands."""

from __future__ import annotations

import json

import click

from acmeeh_admin.cli._helpers import get_format, handle_errors, pass_client
from acmeeh_admin.cli.output import output
from acmeeh_admin.client import AcmeehAdminClient


@click.group()
def certificates():
    """Search and manage certificates."""


@certificates.command()
@click.option("--domain", default=None, help="Filter by domain")
@click.option("--status", default=None, help="Filter by status (active, revoked)")
@click.option("--account-id", default=None, help="Filter by account ID")
@click.option("--serial", default=None, help="Filter by serial number")
@click.option("--expiring-before", default=None, help="Filter by expiry date")
@click.option("--limit", type=int, default=None, help="Max results")
@click.option("--offset", type=int, default=None, help="Offset for pagination")
@handle_errors
@pass_client
@click.pass_context
def search(
    ctx,
    client: AcmeehAdminClient,
    domain: str | None,
    status: str | None,
    account_id: str | None,
    serial: str | None,
    expiring_before: str | None,
    limit: int | None,
    offset: int | None,
):
    """Search certificates with filters."""
    data = client.certificates.search(
        domain=domain,
        status=status,
        account_id=account_id,
        serial=serial,
        expiring_before=expiring_before,
        limit=limit,
        offset=offset,
    )
    output(
        data,
        get_format(ctx),
        columns=["serial_number", "san_values", "not_after", "revoked_at"],
    )


@certificates.command()
@click.argument("serial")
@handle_errors
@pass_client
@click.pass_context
def get(ctx, client: AcmeehAdminClient, serial: str):
    """Get a certificate by serial number."""
    data = client.certificates.get_by_serial(serial)
    output(data, get_format(ctx))


@certificates.command("get-by-fingerprint")
@click.argument("fingerprint")
@handle_errors
@pass_client
@click.pass_context
def get_by_fingerprint(ctx, client: AcmeehAdminClient, fingerprint: str):
    """Get a certificate by SHA-256 fingerprint."""
    data = client.certificates.get_by_fingerprint(fingerprint)
    output(data, get_format(ctx))


@certificates.command("bulk-revoke")
@click.argument("filter_json")
@click.option("--reason", type=int, default=None, help="Revocation reason code")
@click.option("--dry-run", is_flag=True, help="Preview without revoking")
@click.option("--yes", "-y", is_flag=True, help="Do not ask for confirmation")
@handle_errors
@pass_client
@click.pass_context
def bulk_revoke(
    ctx,
    client: AcmeehAdminClient,
    filter_json: str,
    reason: int | None,
    dry_run: bool,
    yes: bool,
):
    """Bulk revoke certificates. FILTER_JSON is a JSON filter object.

    The filter must not be empty. A dry run is always made first: the number of
    matching certificates is shown and, unless --yes is given, confirmed before
    anything is revoked.
    """
    try:
        filt = json.loads(filter_json)
    except json.JSONDecodeError as exc:
        raise click.UsageError(f"FILTER_JSON is not valid JSON: {exc}") from exc
    if not isinstance(filt, dict) or not filt:
        raise click.UsageError(
            "FILTER_JSON must be a non-empty JSON object, e.g. "
            '\'{"domain": "example.com"}\''
        )

    preview = client.certificates.bulk_revoke(filt, reason=reason, dry_run=True)
    if dry_run:
        output(preview, get_format(ctx))
        return

    count = int(preview.get("matching_certificates", 0))
    if count == 0:
        output(preview, get_format(ctx))
        return
    if not yes:
        click.confirm(f"Revoke {count} certificate(s)?", abort=True)
    data = client.certificates.bulk_revoke(
        filt, reason=reason, dry_run=False, confirm_count=count
    )
    output(data, get_format(ctx))

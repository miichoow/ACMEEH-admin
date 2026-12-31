"""Certificates CLI commands."""

from __future__ import annotations

import sys
from typing import Any, BinaryIO, cast

import click

from acmeeh_admin.cli._helpers import (
    description_option,
    get_format,
    given,
    handle_errors,
    json_object,
    pass_client,
    yes_option,
)
from acmeeh_admin.cli.output import output
from acmeeh_admin.client import AcmeehAdminClient
from acmeeh_admin.exceptions import AcmeehConnectionError


def _filter_options(f):
    """Decorator that adds the filters of a certificate search."""
    options = [
        click.option("--domain", default=None, help="Filter by domain"),
        click.option(
            "--status",
            type=click.Choice(["active", "revoked", "expired"]),
            default=None,
            help="Filter by status",
        ),
        click.option(
            "--account-id",
            default=None,
            help="Filter by account ID, thumbprint or EAB kid",
        ),
        click.option("--serial", default=None, help="Filter by serial number"),
        click.option(
            "--fingerprint", default=None, help="Filter by SHA-256 fingerprint (hex)"
        ),
        click.option(
            "--public-key-fingerprint",
            default=None,
            help="Filter by SHA-256 of the public key (hex)",
        ),
        click.option(
            "--eab-kid", default=None, help="Filter by EAB kid of the account"
        ),
        click.option("--expiring-before", default=None, help="Filter by expiry date"),
        click.option("--issued-before", default=None, help="Issued before this date"),
        click.option("--issued-after", default=None, help="Issued after this date"),
    ]
    for option in reversed(options):
        f = option(f)
    return f


@click.group()
def certificates():
    """Search and manage certificates."""


@certificates.command()
@_filter_options
@click.option(
    "--limit", type=int, default=None, help="Max results (page size with --all)"
)
@click.option("--offset", type=int, default=None, help="Offset for pagination")
@click.option("--all", "fetch_all", is_flag=True, help="Fetch every page")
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
    fingerprint: str | None,
    public_key_fingerprint: str | None,
    eab_kid: str | None,
    expiring_before: str | None,
    issued_before: str | None,
    issued_after: str | None,
    limit: int | None,
    offset: int | None,
    fetch_all: bool,
):
    """Search certificates with filters."""
    if account_id is not None:
        account_id = client.resolve.account(account_id)
    filters: dict[str, Any] = {
        "domain": domain,
        "status": status,
        "account_id": account_id,
        "serial": serial,
        "fingerprint": fingerprint,
        "expiring_before": expiring_before,
        "limit": limit,
        **given(
            public_key_fingerprint=public_key_fingerprint,
            eab_kid=eab_kid,
            issued_before=issued_before,
            issued_after=issued_after,
        ),
    }
    if fetch_all:
        if offset is not None:
            raise click.UsageError("--offset cannot be combined with --all.")
        data = client.certificates.search_all(**filters)
    else:
        data = client.certificates.search(offset=offset, **filters)
    output(
        data,
        get_format(ctx),
        columns=["serial_number", "san_values", "not_after", "revoked_at"],
    )


class _FileOnFirstWrite:
    """A file that is opened, and emptied, by the first write.

    A request that the server refuses must not destroy an existing file.
    """

    def __init__(self, path: str) -> None:
        self._path = path
        self._file: BinaryIO | None = None

    @property
    def opened(self) -> bool:
        return self._file is not None

    def write(self, data: bytes) -> int:
        if self._file is None:
            # The caller closes it: see close().
            self._file = open(self._path, "wb")  # noqa: SIM115
        return self._file.write(data)

    def close(self) -> None:
        if self._file is not None:
            self._file.close()


@certificates.command()
@click.option(
    "--as",
    "export_format",
    type=click.Choice(["ndjson", "csv"]),
    default="ndjson",
    show_default=True,
    help="Format of the export",
)
@click.option("--output-file", "-o", default=None, help="Write to a file")
@_filter_options
@handle_errors
@pass_client
def export(
    client: AcmeehAdminClient,
    export_format: str,
    output_file: str | None,
    account_id: str | None,
    **filters: Any,
):
    """Export every matching certificate as NDJSON or CSV, whatever --format is."""
    if account_id is not None:
        account_id = client.resolve.account(account_id)
    filters = given(account_id=account_id, **filters)
    if output_file is None:
        stdout = sys.stdout.buffer
        client.certificates.export(stdout, format=export_format, **filters)
        stdout.flush()
        return
    file = _FileOnFirstWrite(output_file)
    try:
        client.certificates.export(
            cast(BinaryIO, file), format=export_format, **filters
        )
        file.write(b"")  # An empty export is a file too.
        file.close()
    except OSError as exc:
        raise click.ClickException(f"Cannot write {output_file}: {exc}") from exc
    except AcmeehConnectionError:
        if file.opened:
            click.echo(f"{output_file} is incomplete.", err=True)
        raise
    finally:
        file.close()
    click.echo(f"Certificates exported to {output_file}")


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


@certificates.command("get-by-id")
@click.argument("certificate_id", metavar="CERTIFICATE")
@handle_errors
@pass_client
@click.pass_context
def get_by_id(ctx, client: AcmeehAdminClient, certificate_id: str):
    """Get a certificate by its ID, the certificate_id of an order."""
    data = client.certificates.get_by_id(certificate_id)
    output(data, get_format(ctx))


@certificates.command()
@click.argument("serial")
@click.option(
    "--output",
    "-o",
    "out_file",
    type=click.Path(dir_okay=False, writable=True),
    default=None,
    help="Write to this file instead of stdout",
)
@handle_errors
@pass_client
def pem(client: AcmeehAdminClient, serial: str, out_file: str | None):
    """Download the PEM chain of a certificate, leaf first."""
    chain = client.certificates.get_pem(serial)
    if out_file is None:
        click.echo(chain, nl=not chain.endswith("\n"))
        return
    try:
        with open(out_file, "w", encoding="utf-8", newline="\n") as f:
            f.write(chain)
    except OSError as exc:
        raise click.ClickException(f"Cannot write {out_file}: {exc.strerror}") from exc
    click.echo(f"Certificate chain written to {out_file}")


@certificates.command()
@click.argument("serial")
@click.option("--reason", type=int, default=None, help="Revocation reason code")
@description_option
@yes_option
@handle_errors
@pass_client
@click.pass_context
def revoke(
    ctx,
    client: AcmeehAdminClient,
    serial: str,
    reason: int | None,
    description: str | None,
    yes: bool,
):
    """Revoke one certificate."""
    if not yes:
        cert = client.certificates.get_by_serial(serial)
        names = ", ".join(cert.get("san_values") or []) or "no name"
        click.confirm(
            f"Revoke certificate {cert['serial_number']} ({names})? "
            "This cannot be undone.",
            abort=True,
            err=True,
        )
    data = client.certificates.revoke(
        serial, **given(reason=reason, description=description)
    )
    output(data, get_format(ctx))


def _resolve_filter(
    client: AcmeehAdminClient, filter_json: dict[str, Any]
) -> dict[str, Any]:
    """Refuse an empty filter and replace the reference of an account by its ID."""
    if not filter_json:
        raise click.UsageError(
            "FILTER_JSON must be a non-empty JSON object, e.g. "
            '\'{"domain": "example.com"}\''
        )
    account = filter_json.get("account_id")
    if isinstance(account, str):
        return {**filter_json, "account_id": client.resolve.account(account)}
    return filter_json


@certificates.command("request-renewal")
@click.argument("filter_json", callback=json_object)
@click.option("--dry-run", is_flag=True, help="Only count the certificates")
@description_option
@yes_option
@handle_errors
@pass_client
@click.pass_context
def request_renewal(
    ctx,
    client: AcmeehAdminClient,
    filter_json: dict[str, Any],
    dry_run: bool,
    description: str | None,
    yes: bool,
):
    """Ask the ACME clients to renew certificates now. FILTER_JSON is a JSON object.

    The certificates stay valid. Only the clients that support ARI see the
    request, at their next check. A dry run is always made first, as with
    bulk-revoke.
    """
    filter_json = _resolve_filter(client, filter_json)
    preview = client.certificates.request_renewal(filter_json, dry_run=True)
    count = int(preview["matching_certificates"])
    if dry_run or count == 0:
        output(preview, get_format(ctx))
        return
    if not yes:
        click.confirm(
            f"Ask for the renewal of {count} certificate(s)?", abort=True, err=True
        )
    data = client.certificates.request_renewal(
        filter_json, confirm_count=count, **given(description=description)
    )
    output(data, get_format(ctx))


@certificates.command("bulk-revoke")
@click.argument("filter_json", callback=json_object)
@click.option("--reason", type=int, default=None, help="Revocation reason code")
@click.option("--dry-run", is_flag=True, help="Preview without revoking")
@click.option("--yes", "-y", is_flag=True, help="Do not ask for confirmation")
@handle_errors
@pass_client
@click.pass_context
def bulk_revoke(
    ctx,
    client: AcmeehAdminClient,
    filter_json: dict[str, Any],
    reason: int | None,
    dry_run: bool,
    yes: bool,
):
    """Bulk revoke certificates. FILTER_JSON is a JSON filter object.

    The filter must not be empty. A dry run is always made first: the number of
    matching certificates is shown and, unless --yes is given, confirmed before
    anything is revoked. The server stops after some time: the request is
    repeated until no certificate is left, or one cannot be revoked. Exits with
    code 1 when some of the matching certificates were not revoked.
    """
    filter_json = _resolve_filter(client, filter_json)
    preview = client.certificates.bulk_revoke(filter_json, reason=reason, dry_run=True)
    if dry_run:
        output(preview, get_format(ctx))
        return

    count = int(preview.get("matching_certificates", 0))
    if count == 0:
        output(preview, get_format(ctx))
        return
    if not yes:
        click.confirm(f"Revoke {count} certificate(s)?", abort=True, err=True)
    data = client.certificates.bulk_revoke(
        filter_json, reason=reason, dry_run=False, confirm_count=count
    )
    # An ACMEEH before 2.6.0 has no "remaining".
    remaining = data.get("remaining", 0)
    while remaining and data["revoked"] and not data["errors"]:
        # Said now: the next request may fail.
        click.echo(f"{count - remaining} of {count} revoked.", err=True)
        done = data["revoked"]
        data = client.certificates.bulk_revoke(
            filter_json, reason=reason, dry_run=False, confirm_count=remaining
        )
        remaining = data["remaining"]
        progress = data["revoked"]
        data = {**data, "revoked": done + progress, "total_matched": count}
        if not progress:
            break
    output(data, get_format(ctx))
    if data.get("errors"):
        # The server lists 50 errors at most: only the counts give the total.
        failed = data["total_matched"] - data["revoked"] - remaining
        click.echo(f"Error: {failed} certificate(s) could not be revoked.", err=True)
    if remaining:
        click.echo(
            f"Error: {remaining} certificate(s) are left. Run the command again.",
            err=True,
        )
    if data.get("errors") or remaining:
        sys.exit(1)

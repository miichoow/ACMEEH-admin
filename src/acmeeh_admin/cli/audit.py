"""Audit log CLI commands."""

from __future__ import annotations

import warnings
from typing import Any

import click

from acmeeh_admin.cli._helpers import (
    get_format,
    given,
    handle_errors,
    page_options,
    pass_client,
)
from acmeeh_admin.cli.output import output
from acmeeh_admin.client import AcmeehAdminClient
from acmeeh_admin.exceptions import AcmeehExportTruncatedWarning


@click.group()
def audit():
    """View and export audit logs."""


@audit.command("list")
@click.option("--limit", type=int, default=None, help="Page size")
@click.option("--cursor", default=None, help="Pagination cursor")
@click.option("--action", default=None, help="Filter by action")
@click.option("--user-id", default=None, help="Filter by username or user ID")
@click.option("--since", default=None, help="Filter: entries after this timestamp")
@click.option("--until", default=None, help="Filter: entries before this timestamp")
@click.option("--all", "fetch_all", is_flag=True, help="Fetch every page")
@handle_errors
@pass_client
@click.pass_context
def list_audit(
    ctx,
    client: AcmeehAdminClient,
    limit: int | None,
    cursor: str | None,
    action: str | None,
    user_id: str | None,
    since: str | None,
    until: str | None,
    fetch_all: bool,
):
    """List audit log entries (single page, or every page with --all)."""
    if user_id is not None:
        user_id = client.resolve.user(user_id)
    filters = {"action": action, "user_id": user_id, "since": since, "until": until}
    if fetch_all:
        if cursor is not None:
            raise click.UsageError("--cursor cannot be combined with --all.")
        data = client.audit.list_all(
            limit=limit,
            **{k: v for k, v in filters.items() if v is not None},
        )
        next_cursor = None
    else:
        data, next_cursor = client.audit.list_page(
            limit=limit, cursor=cursor, **filters
        )
    fmt = get_format(ctx)
    if fmt == "table":
        data = [
            {**e, "description": (e.get("details") or {}).get("description")}
            for e in data
        ]
    output(
        data,
        fmt,
        columns=["id", "action", "user_id", "created_at", "description", "details"],
    )
    if next_cursor:
        # stderr keeps stdout a clean table / JSON document.
        click.echo(
            f"More entries available: pass --cursor {next_cursor} for the next page "
            "(repeat the same filters).",
            err=True,
        )


@audit.command()
@click.option("--nonce", default=None, help="Filter by nonce")
@click.option("--client-ip", default=None, help="Filter by client address")
@click.option("--since", default=None, help="Filter: used at or after this timestamp")
@click.option("--until", default=None, help="Filter: used at or before this timestamp")
@page_options
@handle_errors
@pass_client
@click.pass_context
def nonces(
    ctx,
    client: AcmeehAdminClient,
    nonce: str | None,
    client_ip: str | None,
    since: str | None,
    until: str | None,
    page: dict[str, Any],
    fetch_all: bool,
):
    """List the nonces that ACME clients have used, newest first.

    Empty unless the server records them (nonce.audit_consumed).
    """
    filters = given(nonce=nonce, client_ip=client_ip, since=since, until=until)
    method = client.audit.nonces_all if fetch_all else client.audit.nonces
    data = method(**filters, **page)
    output(
        data,
        get_format(ctx),
        columns=["consumed_at", "client_ip", "nonce"],
        full=["nonce"],
    )


@audit.command()
@click.option("--action", default=None, help="Filter by action")
@click.option("--user-id", default=None, help="Filter by username or user ID")
@click.option("--since", default=None, help="Filter: entries after this timestamp")
@click.option("--until", default=None, help="Filter: entries before this timestamp")
@click.option("--output-file", "-o", default=None, help="Write NDJSON to file")
@handle_errors
@pass_client
def export(
    client: AcmeehAdminClient,
    action: str | None,
    user_id: str | None,
    since: str | None,
    until: str | None,
    output_file: str | None,
):
    """Export audit log as NDJSON (one JSON entry per line, whatever --format is)."""
    import json

    if user_id is not None:
        user_id = client.resolve.user(user_id)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        entries = client.audit.export(
            action=action,
            user_id=user_id,
            since=since,
            until=until,
        )
    for item in caught:
        if issubclass(item.category, AcmeehExportTruncatedWarning):
            click.echo(f"Warning: {item.message}", err=True)
        else:
            warnings.warn(item.message, item.category, stacklevel=1)
    if output_file:
        try:
            with open(output_file, "w", encoding="utf-8") as f:
                f.writelines(json.dumps(entry, default=str) + "\n" for entry in entries)
        except OSError as exc:
            raise click.ClickException(f"Cannot write {output_file}: {exc}") from exc
        click.echo(f"Exported {len(entries)} entries to {output_file}")
    else:
        for entry in entries:
            click.echo(json.dumps(entry, default=str))

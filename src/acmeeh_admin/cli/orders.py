"""ACME orders CLI commands."""

from __future__ import annotations

from typing import Any

import click

from acmeeh_admin.cli._helpers import get_format, handle_errors, pass_client
from acmeeh_admin.cli.output import output
from acmeeh_admin.client import AcmeehAdminClient


def _names(order: dict[str, Any]) -> str:
    """Return the identifiers of an order as one readable text."""
    return ", ".join(i["value"] for i in order["identifiers"])


@click.group()
def orders():
    """Inspect ACME orders."""


@orders.command("list")
@click.option(
    "--status",
    type=click.Choice(["pending", "ready", "processing", "valid", "invalid"]),
    default=None,
    help="Filter by order status",
)
@click.option(
    "--account-id",
    default=None,
    help="Filter by account ID, thumbprint or EAB kid",
)
@click.option("--domain", default=None, help="Filter by identifier (exact match)")
@click.option(
    "--created-before", default=None, help="ISO 8601 upper bound on created_at"
)
@click.option(
    "--created-after", default=None, help="ISO 8601 lower bound on created_at"
)
@click.option(
    "--limit", type=int, default=None, help="Max results (page size with --all)"
)
@click.option("--offset", type=int, default=None, help="Offset for pagination")
@click.option("--all", "fetch_all", is_flag=True, help="Fetch every page")
@handle_errors
@pass_client
@click.pass_context
def list_orders(
    ctx,
    client: AcmeehAdminClient,
    status: str | None,
    account_id: str | None,
    domain: str | None,
    created_before: str | None,
    created_after: str | None,
    limit: int | None,
    offset: int | None,
    fetch_all: bool,
):
    """List ACME orders, newest first."""
    if fetch_all and offset is not None:
        raise click.UsageError("--offset cannot be combined with --all.")
    if account_id is not None:
        account_id = client.resolve.account(account_id)
    filters: dict[str, Any] = {
        "status": status,
        "account_id": account_id,
        "domain": domain,
        "created_before": created_before,
        "created_after": created_after,
        "limit": limit,
    }
    if fetch_all:
        data = client.orders.list_all(**filters)
    else:
        data = client.orders.list(offset=offset, **filters)
    fmt = get_format(ctx)
    output(
        [{**o, "identifiers": _names(o)} for o in data] if fmt == "table" else data,
        fmt,
        columns=["id", "status", "identifiers", "created_at", "account_id"],
    )

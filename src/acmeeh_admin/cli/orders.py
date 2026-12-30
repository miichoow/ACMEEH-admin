"""ACME orders CLI commands."""

from __future__ import annotations

from typing import Any

import click

from acmeeh_admin.cli._helpers import (
    description_option,
    get_format,
    given,
    handle_errors,
    pass_client,
    yes_option,
)
from acmeeh_admin.cli.output import display, output
from acmeeh_admin.client import AcmeehAdminClient


def _names(order: dict[str, Any]) -> str:
    """Return the identifiers of an order as one readable text."""
    return ", ".join(i["value"] for i in order["identifiers"])


@click.group()
def orders():
    """Inspect and cancel ACME orders."""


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


@orders.command()
@click.argument("order_id", metavar="ORDER")
@handle_errors
@pass_client
@click.pass_context
def get(ctx, client: AcmeehAdminClient, order_id: str):
    """Show an order, its challenges and why they failed."""
    data = client.orders.get(order_id)
    fmt = get_format(ctx)
    if fmt != "table":
        output(data, fmt)
        return

    order = {k: v for k, v in data.items() if k != "authorizations"}
    output({**order, "identifiers": _names(order)}, fmt)
    rows, errors = [], []
    for authz in data["authorizations"]:
        name = authz["identifier"]["value"]
        if authz["wildcard"] and not name.startswith("*."):
            name = f"*.{name}"
        for challenge in authz["challenges"]:
            rows.append(
                {
                    "identifier": name,
                    "authorization": authz["status"],
                    "challenge": challenge["type"],
                    "status": challenge["status"],
                    "retries": challenge["retry_count"],
                    "updated_at": challenge["updated_at"],
                }
            )
            if error := challenge["error"]:
                reason = error.get("detail") or error.get("type") or error
                errors.append(f"  {name} ({challenge['type']}): {display(reason)}")
    click.echo()
    output(rows, fmt)
    if errors:
        # Below the table, which would cut them.
        click.echo("\nValidation errors:")
        click.echo("\n".join(errors))


@orders.command()
@click.argument("order_id", metavar="ORDER")
@description_option
@yes_option
@handle_errors
@pass_client
@click.pass_context
def cancel(
    ctx, client: AcmeehAdminClient, order_id: str, description: str | None, yes: bool
):
    """Cancel a pending or ready order."""
    if not yes:
        click.confirm("Cancel this order? This cannot be undone.", abort=True, err=True)
    data = client.orders.cancel(order_id, **given(description=description))
    fmt = get_format(ctx)
    output({**data, "identifiers": _names(data)} if fmt == "table" else data, fmt)

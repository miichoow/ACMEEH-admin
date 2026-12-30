"""Statistics and server state CLI commands."""

from __future__ import annotations

import click

from acmeeh_admin.cli._helpers import get_format, given, handle_errors, pass_client
from acmeeh_admin.cli.output import flatten, output
from acmeeh_admin.client import AcmeehAdminClient


@click.group()
def system():
    """Statistics and state of the server."""


@system.command()
@handle_errors
@pass_client
@click.pass_context
def stats(ctx, client: AcmeehAdminClient):
    """Count the accounts, orders and certificates by state."""
    data = client.system.get_stats()
    fmt = get_format(ctx)
    output(flatten(data) if fmt == "table" else data, fmt)


@system.command()
@click.option("--since", default=None, help="First day (YYYY-MM-DD)")
@click.option("--until", default=None, help="Last day (YYYY-MM-DD, default: today)")
@handle_errors
@pass_client
@click.pass_context
def timeseries(ctx, client: AcmeehAdminClient, since: str | None, until: str | None):
    """Count the orders and certificates of each day, by default for 30 days."""
    data = client.system.get_timeseries(**given(since=since, until=until))
    fmt = get_format(ctx)
    output(data["days"] if fmt == "table" else data, fmt)


@system.command()
@handle_errors
@pass_client
@click.pass_context
def status(ctx, client: AcmeehAdminClient):
    """Show the version and internal state of the process that answers."""
    data = client.system.get_status()
    fmt = get_format(ctx)
    if fmt != "table":
        output(data, fmt)
        return
    # ACMEEH up to 2.5.0 does not report the hooks.
    hooks = dict(data.get("hooks") or {})
    loaded = hooks.pop("loaded", [])
    output(flatten({**data, "hooks": hooks}), fmt)
    if loaded:
        click.echo()
        output(
            [
                {"hook": h["class"], **h, "events": ", ".join(h["events"])}
                for h in loaded
            ],
            fmt,
            columns=["hook", "dispatched", "errors", "events"],
            full=["hook", "events"],
        )

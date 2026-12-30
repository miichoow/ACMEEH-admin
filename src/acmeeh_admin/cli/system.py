"""Statistics and server state CLI commands."""

from __future__ import annotations

from typing import Any

import click

from acmeeh_admin.cli._helpers import (
    description_option,
    get_format,
    given,
    handle_errors,
    pass_client,
)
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
    if fmt != "table":
        output(data, fmt)
        return
    # The server sorts the fields by name.
    output([{"date": day["date"], **day} for day in data["days"]], fmt)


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


def _one_line_each(value: Any, name: str = "") -> dict[str, Any]:
    """Return every setting under its dotted name; the entries of a list are numbered."""
    if isinstance(value, list) and any(isinstance(v, dict) for v in value):
        value = {str(i): v for i, v in enumerate(value)}
    if isinstance(value, dict) and value:
        lines: dict[str, Any] = {}
        for key, item in value.items():
            lines.update(_one_line_each(item, f"{name}.{key}" if name else str(key)))
        return lines
    if isinstance(value, list):
        value = ", ".join(str(v) for v in value)
    return {name: None if value == {} else value}


@system.command()
@handle_errors
@pass_client
@click.pass_context
def config(ctx, client: AcmeehAdminClient):
    """Show the settings of the process that answers, without the secrets."""
    data = client.system.get_config()
    fmt = get_format(ctx)
    if fmt == "table":
        data = {
            "hostname": data["hostname"],
            "pid": data["pid"],
            **_one_line_each(data["settings"]),
            **dict.fromkeys(data["hidden"], "(hidden)"),
        }
    output(data, fmt)


@system.command()
@description_option
@handle_errors
@pass_client
@click.pass_context
def reload(ctx, client: AcmeehAdminClient, description: str | None):
    """Have every server process read its configuration file again."""
    data = client.system.reload(**given(description=description))
    fmt = get_format(ctx)
    output(_one_line_each(data) if fmt == "table" else data, fmt)

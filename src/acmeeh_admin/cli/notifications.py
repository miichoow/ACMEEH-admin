"""Notifications CLI commands."""

from __future__ import annotations

import sys

import click

from acmeeh_admin.cli._helpers import get_format, handle_errors, pass_client
from acmeeh_admin.cli.output import output
from acmeeh_admin.client import AcmeehAdminClient


@click.group()
def notifications():
    """Manage notifications."""


@notifications.command("list")
@click.option(
    "--status",
    type=click.Choice(["pending", "sent", "failed"]),
    default=None,
    help="Filter by status",
)
@click.option("--limit", type=int, default=None, help="Page size")
@click.option("--offset", type=int, default=None, help="Offset")
@click.option("--all", "fetch_all", is_flag=True, help="Fetch every page")
@handle_errors
@pass_client
@click.pass_context
def list_notifications(
    ctx,
    client: AcmeehAdminClient,
    status: str | None,
    limit: int | None,
    offset: int | None,
    fetch_all: bool,
):
    """List notifications."""
    if fetch_all:
        if offset is not None:
            raise click.UsageError("--offset cannot be combined with --all.")
        data = client.notifications.list_all(status=status, limit=limit)
    else:
        data = client.notifications.list(status=status, limit=limit, offset=offset)
    output(
        data,
        get_format(ctx),
        columns=["id", "notification_type", "recipient", "status", "created_at"],
    )


@notifications.command()
@click.argument("notification_id", metavar="[NOTIFICATION]", required=False)
@handle_errors
@pass_client
@click.pass_context
def retry(ctx, client: AcmeehAdminClient, notification_id: str | None):
    """Retry one failed notification, or all of them when none is given.

    With NOTIFICATION, exits with code 1 when it could not be sent.
    """
    if notification_id is None:
        output(client.notifications.retry(), get_format(ctx))
        return
    data = client.notifications.retry_one(notification_id)
    output(data, get_format(ctx))
    if data["status"] != "sent":
        click.echo("Error: the notification could not be sent.", err=True)
        sys.exit(1)


@notifications.command()
@click.option(
    "--days", type=int, default=30, help="Purge notifications older than N days"
)
@handle_errors
@pass_client
@click.pass_context
def purge(ctx, client: AcmeehAdminClient, days: int):
    """Purge old sent notifications."""
    data = client.notifications.purge(days)
    output(data, get_format(ctx))


@notifications.command()
@handle_errors
@pass_client
@click.pass_context
def test(ctx, client: AcmeehAdminClient):
    """Send a test message to your own address, to check the SMTP settings."""
    output(client.notifications.send_test(), get_format(ctx))

"""Certificate authority CLI commands."""

from __future__ import annotations

import click

from acmeeh_admin.cli._helpers import (
    description_option,
    get_format,
    given,
    handle_errors,
    pass_client,
    yes_option,
)
from acmeeh_admin.cli.output import output
from acmeeh_admin.client import AcmeehAdminClient


@click.group()
def ca():
    """Check the certificate authority."""


@ca.command("test-sign")
@yes_option
@handle_errors
@pass_client
@click.pass_context
def test_sign(ctx, client: AcmeehAdminClient, yes: bool):
    """Have the CA sign a throwaway certificate, to check that issuance works."""
    if not yes:
        click.confirm(
            "The CA will issue a real certificate, valid for one day, that ACMEEH "
            "does not store. Continue?",
            abort=True,
            err=True,
        )
    data = client.ca.test_sign()
    output(data, get_format(ctx))


@ca.command("reset-circuit-breaker")
@description_option
@handle_errors
@pass_client
@click.pass_context
def reset_circuit_breaker(ctx, client: AcmeehAdminClient, description: str | None):
    """Have every server process call the CA again, once the CA works."""
    data = client.ca.reset_circuit_breaker(**given(description=description))
    output(data, get_format(ctx))

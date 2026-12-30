"""CLI helper decorators and utilities."""

from __future__ import annotations

import functools
import json
import re
import sys
from typing import Any

import click

from acmeeh_admin.cli.config import (
    get_api_prefix,
    get_server_url,
    get_token,
    get_verify_ssl,
)
from acmeeh_admin.client import AcmeehAdminClient
from acmeeh_admin.exceptions import (
    AcmeehAdminError,
    AcmeehConnectionError,
    AcmeehInvalidArgumentError,
)

# A JWK thumbprint (43 base64url characters) that the parser takes for an option.
_DASHED_THUMBPRINT_RE = re.compile(r"-[A-Za-z0-9_-]{42}")


class AccountCommand(click.Command):
    """Command that explains how to pass a thumbprint starting with a hyphen."""

    def parse_args(self, ctx: click.Context, args: list[str]) -> list[str]:
        dashed = any(_DASHED_THUMBPRINT_RE.fullmatch(arg) for arg in args)
        try:
            return super().parse_args(ctx, args)
        except click.UsageError as exc:
            if not dashed:
                raise
            raise click.UsageError(
                f"{exc.format_message()}\nIf a thumbprint starts with '-', "
                "put -- before it.",
                ctx,
            ) from exc


class AccountGroup(click.Group):
    """Group whose commands take ACME accounts."""

    command_class = AccountCommand


def pass_client(f):
    """Decorator that injects an ``AcmeehAdminClient`` into the command."""

    @click.pass_context
    @functools.wraps(f)
    def wrapper(ctx, *args, **kwargs):
        server_url = get_server_url(ctx.obj.get("server"))
        if not server_url:
            click.echo(
                "Error: No server URL. Use --server, ACMEEH_ADMIN_URL, or 'acmeeh-admin login'.",
                err=True,
            )
            sys.exit(1)

        token = get_token(ctx.obj.get("token"), server_url)
        api_prefix = get_api_prefix(ctx.obj.get("api_prefix"), server_url)
        # Resolve verify_ssl: CLI --no-verify-ssl sets False, else check config/env
        cli_verify = ctx.obj.get("verify_ssl")
        # Only treat as explicit CLI override if --no-verify-ssl was actually passed
        verify_ssl = get_verify_ssl(
            cli_verify if cli_verify is False else None, server_url
        )
        client = AcmeehAdminClient(
            server_url,
            token=token,
            verify_ssl=verify_ssl,
            api_prefix=api_prefix,
        )
        return f(client, *args, **kwargs)

    return wrapper


def handle_errors(f):
    """Decorator that catches API errors and prints them cleanly."""

    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except AcmeehConnectionError as exc:
            click.echo(f"Connection error: {exc.detail}", err=True)
            sys.exit(1)
        except AcmeehAdminError as exc:
            click.echo(f"Error [{exc.status_code}]: {exc.detail}", err=True)
            sys.exit(1)
        except AcmeehInvalidArgumentError as exc:
            click.echo(f"Error: {exc}", err=True)
            sys.exit(1)

    return wrapper


def get_format(ctx: click.Context) -> str:
    """Get the output format from the root context."""
    return ctx.obj.get("format", "table")


def json_object(
    ctx: click.Context,
    param: click.Parameter,
    value: str,
) -> dict[str, Any]:
    """Click callback: parse an argument as a JSON object or fail with a usage error."""
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        raise click.BadParameter(f"invalid JSON ({exc})", ctx=ctx, param=param) from exc
    if not isinstance(parsed, dict):
        raise click.BadParameter("must be a JSON object", ctx=ctx, param=param)
    return parsed


description_option = click.option(
    "--description",
    "-d",
    default=None,
    help="Reason or ticket number, kept in the audit log",
)


yes_option = click.option("--yes", is_flag=True, help="Do not ask for confirmation")


def page_options(f):
    """Decorator that adds ``--limit``, ``--offset`` and ``--all`` to a list.

    The command receives *page*, the given limit and offset, and *fetch_all*.
    """

    @click.option(
        "--limit", type=int, default=None, help="Max results (page size with --all)"
    )
    @click.option("--offset", type=int, default=None, help="Offset for pagination")
    @click.option("--all", "fetch_all", is_flag=True, help="Fetch every page")
    @functools.wraps(f)
    def wrapper(*args, limit, offset, fetch_all, **kwargs):
        if fetch_all and offset is not None:
            raise click.UsageError("--offset cannot be combined with --all.")
        page = given(limit=limit, offset=offset)
        return f(*args, page=page, fetch_all=fetch_all, **kwargs)

    return wrapper


def authorization_row(authz: dict[str, Any]) -> dict[str, Any]:
    """Return an authorization for a table, its identifier written like a name."""
    name = authz["identifier"]["value"]
    if authz["wildcard"] and not name.startswith("*."):
        name = f"*.{name}"
    row = {k: v for k, v in authz.items() if k not in ("wildcard", "challenges")}
    return {**row, "identifier": name}


def given(**kwargs: Any) -> dict[str, Any]:
    """Return the options that the user gave (those that are not ``None``)."""
    return {name: value for name, value in kwargs.items() if value is not None}

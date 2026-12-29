"""CLI output formatting (table and JSON)."""

from __future__ import annotations

import json
import sys
import unicodedata
from collections.abc import Collection
from typing import Any

import click


def escape_unencodable_output() -> None:
    """Escape the characters that the standard streams cannot encode.

    On Windows, redirected output uses a legacy code page: without this, one
    character outside of it aborts the command with a ``UnicodeEncodeError``.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        # Keep an error handler chosen by the user with PYTHONIOENCODING.
        if reconfigure and stream.errors in ("strict", "surrogateescape"):
            reconfigure(errors="backslashreplace")


def format_json(data: Any) -> str:
    """Pretty-print data as JSON."""
    return json.dumps(data, indent=2, default=str)


def display(value: Any) -> str:
    """Return *value* as text that stays on one line of a table.

    Line breaks and other control characters are shown as escapes: they would
    split a row, or be interpreted by the terminal.
    """
    if value is None:
        return ""
    return "".join(
        ch.encode("unicode_escape").decode("ascii")
        if unicodedata.category(ch) in ("Cc", "Zl", "Zp")
        else ch
        for ch in str(value)
    )


def flatten(data: dict[str, Any]) -> dict[str, Any]:
    """Turn nested objects into dotted keys, to show one value per line."""
    flat: dict[str, Any] = {}
    for key, value in data.items():
        if isinstance(value, dict):
            flat.update({f"{key}.{k}": v for k, v in flatten(value).items()})
        else:
            flat[key] = value
    return flat


def format_table(
    rows: list[dict[str, Any]],
    columns: list[str] | None = None,
    full: Collection[str] = (),
) -> str:
    """Format a list of dicts as an aligned text table.

    If *columns* is None, uses the keys from the first row.
    The columns in *full* are never cut.
    """
    if not rows:
        return "(no results)"

    if columns is None:
        columns = list(rows[0].keys())

    # Compute column widths
    widths = {col: len(col) for col in columns}
    str_rows = []
    for row in rows:
        str_row = {}
        for col in columns:
            s = display(row.get(col, ""))
            # Truncate long values for table display
            if len(s) > 60 and col not in full:
                s = s[:57] + "..."
            str_row[col] = s
            widths[col] = max(widths[col], len(s))
        str_rows.append(str_row)

    # Build header
    header = "  ".join(col.upper().ljust(widths[col]) for col in columns)
    separator = "  ".join("-" * widths[col] for col in columns)

    # Build rows
    lines = [header, separator]
    for sr in str_rows:
        line = "  ".join(sr[col].ljust(widths[col]) for col in columns)
        lines.append(line)

    return "\n".join(lines)


def output(
    data: Any,
    fmt: str = "table",
    columns: list[str] | None = None,
    full: Collection[str] = (),
) -> None:
    """Print data in the chosen format (*full*: table columns that are never cut)."""
    if fmt == "json":
        click.echo(format_json(data))
    elif isinstance(data, list):
        click.echo(format_table(data, columns, full))
    elif isinstance(data, dict):
        # Single record: display as key-value pairs
        if fmt == "table":
            max_key = max(len(str(k)) for k in data) if data else 0
            for k, v in data.items():
                click.echo(f"  {str(k).ljust(max_key)}  {display(v)}")
        else:
            click.echo(format_json(data))
    else:
        click.echo(str(data))

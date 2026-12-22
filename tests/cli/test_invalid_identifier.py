"""The CLI reports an unusable identifier instead of crashing."""

from __future__ import annotations

from acmeeh_admin.cli.main import cli


def test_cli_prints_error_and_exits_1(runner):
    result = runner.invoke(
        cli,
        ["--server", "https://test.local", "--token", "t", "users", "get", ".."],
    )
    assert result.exit_code == 1
    assert "Invalid value for a URL path segment" in result.output

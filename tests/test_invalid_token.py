"""A token that cannot be put in a header is reported cleanly."""

from __future__ import annotations

import pytest
from click.testing import CliRunner

from acmeeh_admin import AcmeehAdminClient, AcmeehInvalidArgumentError
from acmeeh_admin.cli.main import cli


def test_library():
    with pytest.raises(AcmeehInvalidArgumentError, match="non-ASCII"):
        AcmeehAdminClient("https://acme.test", token="tok\u20ac").users.list()


def test_cli():
    result = CliRunner().invoke(
        cli,
        ["--server", "https://acme.test", "--token", "tok\u20ac", "users", "list"],
        catch_exceptions=False,
    )
    assert result.exit_code == 1
    assert "non-ASCII" in result.stderr

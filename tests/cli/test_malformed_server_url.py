"""A malformed server URL is reported as an error, not as a traceback."""

from __future__ import annotations

import pytest

from acmeeh_admin import AcmeehAdminClient, AcmeehConnectionError
from acmeeh_admin.cli import config
from acmeeh_admin.cli.main import cli

MALFORMED = ["http://[", "http://a..b", "http://acme.test:99999", "acme.test:1"]


@pytest.mark.parametrize("url", MALFORMED)
def test_library(url):
    with pytest.raises(AcmeehConnectionError):
        AcmeehAdminClient(url, token="t").users.list()


@pytest.mark.parametrize("url", MALFORMED)
@pytest.mark.parametrize("saved", [{}, {"server_url": "https://ok.test", "token": "t"}])
@pytest.mark.parametrize("command", [["users", "list"], ["login"]])
def test_cli(runner, url, saved, command):
    config.save_config(saved)
    result = runner.invoke(cli, ["--server", url, *command], input="u\np\n")
    assert isinstance(result.exception, SystemExit)
    assert result.exit_code == 1
    assert "Connection error: Cannot connect to" in result.stderr


def test_malformed_saved_url_does_not_break_another_server(runner):
    config.save_config({"server_url": "http://[", "token": "t"})
    assert config.get_token(None, "https://ok.test") is None

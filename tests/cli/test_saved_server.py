"""The saved token is only used with the server it was obtained from."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from acmeeh_admin.cli import config
from acmeeh_admin.cli.main import cli

SAVED = "https://acme.test"


@pytest.fixture(autouse=True)
def _saved_login():
    config.save_config(
        {
            "server_url": SAVED,
            "token": "saved-tok",
            "verify_ssl": False,
            "api_prefix": "/saved",
        }
    )


def _client_args(runner, *args):
    with patch("acmeeh_admin.cli._helpers.AcmeehAdminClient") as factory:
        factory.return_value.users.list.return_value = []
        result = runner.invoke(cli, [*args, "users", "list"], catch_exceptions=False)
    return factory.call_args.kwargs, result


@pytest.mark.parametrize(
    "server",
    [SAVED, f"{SAVED}/", "HTTPS://ACME.test", "https://acme.test:443"],
)
def test_same_server_gets_the_saved_settings(runner, server):
    kwargs, result = _client_args(runner, "--server", server)
    assert kwargs["token"] == "saved-tok"
    assert kwargs["verify_ssl"] is False
    assert kwargs["api_prefix"] == "/saved"
    assert "Warning" not in result.stderr


@pytest.mark.parametrize(
    "server",
    [
        "https://evil.test",
        "http://acme.test",
        "https://acme.test:8443",
        "https://acme.test/other",
        "https://acme.test:port",
    ],
)
def test_other_server_gets_nothing_saved(runner, server):
    kwargs, result = _client_args(runner, "--server", server)
    assert kwargs["token"] is None
    assert kwargs["verify_ssl"] is True
    assert kwargs["api_prefix"] == "/api"
    assert "was not sent" in result.stderr


def test_other_server_from_environment(runner, monkeypatch):
    monkeypatch.setenv("ACMEEH_ADMIN_URL", "https://evil.test")
    kwargs, _ = _client_args(runner)
    assert kwargs["token"] is None


def test_explicit_token_is_sent_anywhere(runner):
    kwargs, _ = _client_args(runner, "--server", "https://evil.test", "--token", "mine")
    assert kwargs["token"] == "mine"


def test_explicit_prefix_applies_to_any_server(runner):
    kwargs, _ = _client_args(
        runner, "--server", "https://evil.test", "--api-prefix", "/mine"
    )
    assert kwargs["api_prefix"] == "/mine"


@pytest.mark.parametrize(
    ("server", "prefix"), [(SAVED, "/saved"), ("https://new.test", "/api")]
)
def test_login_only_reuses_the_prefix_of_the_same_server(runner, server, prefix):
    with patch("acmeeh_admin.cli.auth.AcmeehAdminClient") as factory:
        factory.return_value.login.return_value = {"token": "t"}
        result = runner.invoke(cli, ["--server", server, "login"], input="u\np\n")
    assert result.exit_code == 0
    assert factory.call_args.kwargs["api_prefix"] == prefix
    assert config.load_config()["api_prefix"] == prefix


def test_logout_on_another_server_keeps_the_saved_token(runner):
    result = runner.invoke(cli, ["--server", "https://evil.test", "logout"])
    assert result.exit_code == 0
    assert config.load_config()["token"] == "saved-tok"

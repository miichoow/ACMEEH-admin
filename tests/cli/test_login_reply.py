"""A login answer that is not the one of ACMEEH is reported as an error."""

from __future__ import annotations

import pytest
import responses

from acmeeh_admin import AcmeehAdminClient, AcmeehAdminError
from acmeeh_admin.cli import config
from acmeeh_admin.cli.main import cli

BASE = "https://acme.test"
URL = f"{BASE}/api/auth/login"


@pytest.mark.parametrize("body", [[], "ok", {}, {"token": None}, {"token": 5}])
def test_reply_without_a_token(runner, mocked_responses, body):
    mocked_responses.add(responses.POST, URL, json=body)
    client = AcmeehAdminClient(BASE, token="old")
    with pytest.raises(AcmeehAdminError, match="does not contain a token"):
        client.login("u", "p")
    assert client.token == "old"

    result = runner.invoke(cli, ["--server", BASE, "login"], input="u\np\n")
    assert isinstance(result.exception, SystemExit)
    assert result.exit_code == 1
    assert "Login failed [200]" in result.stderr
    assert config.load_config() == {}


@pytest.mark.parametrize("user", [None, [], {}])
def test_reply_without_user_details(runner, mocked_responses, user):
    mocked_responses.add(responses.POST, URL, json={"token": "t", "user": user})
    result = runner.invoke(cli, ["--server", BASE, "login"], input="bob\np\n")
    assert result.exit_code == 0
    assert "Logged in as bob" in result.output
    assert config.load_config()["token"] == "t"

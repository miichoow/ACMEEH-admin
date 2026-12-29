"""The config file cannot be written, for example because it is mounted read-only."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from acmeeh_admin.cli.main import cli

USER = "11111111-1111-1111-1111-111111111111"


@pytest.fixture
def run(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"server_url": "https://acme.test", "token": "t"}))
    client = MagicMock(token="t")
    client.resolve.user.return_value = USER
    client.users.me.return_value = {"id": USER}
    client.users.revoke_sessions.return_value = {"id": USER}
    client.users.reset_password.return_value = {"password": "new-password"}
    client.login.return_value = {"token": "t2"}

    def invoke(*args, **kwargs):
        with (
            patch("acmeeh_admin.cli.config.CONFIG_PATH", path),
            patch(
                "acmeeh_admin.cli.config.os.open",
                side_effect=PermissionError(13, "Permission denied"),
            ),
            patch("acmeeh_admin.cli._helpers.AcmeehAdminClient", return_value=client),
            patch("acmeeh_admin.cli.auth.AcmeehAdminClient", return_value=client),
        ):
            return CliRunner().invoke(cli, args, **kwargs)

    return invoke


@pytest.mark.parametrize(
    ("args", "shown"),
    [
        (["users", "revoke-sessions", USER], USER),
        (["users", "reset-password"], "new-password"),
    ],
)
def test_what_the_server_did_is_still_a_success(run, args, shown):
    result = run(*args)
    assert result.exit_code == 0, result.output
    assert shown in result.stdout
    assert "Warning: Cannot write the config file" in result.stderr
    assert "acmeeh-admin login" in result.stderr


@pytest.mark.parametrize("args", [["login"], ["logout"]])
def test_login_and_logout_explain_the_failure(run, args):
    result = run(*args, input="jdoe\npassword\n")
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "Error: Cannot write the config file" in result.stderr

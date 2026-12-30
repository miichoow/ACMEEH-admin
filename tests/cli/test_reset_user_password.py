"""CLI: users reset-password USER."""

from __future__ import annotations

import pytest

from acmeeh_admin.cli.config import load_config, save_config

SERVER = "https://test.local"


@pytest.fixture
def saved(named):
    """A saved token which is the one the client uses (see the invoke fixture)."""
    named.token = "tok-123"
    named.users.reset_password.return_value = {"id": "user-id", "password": "new-pw"}
    save_config({"server_url": SERVER, "token": "tok-123"})
    return named


def test_another_user(invoke, saved):
    saved.users.me.return_value = {"id": "someone-else"}
    result = invoke("users", "reset-password", "jdoe")
    assert result.exit_code == 0
    assert "new-pw" in result.output
    assert "login" not in result.output
    saved.resolve.user.assert_called_once_with("jdoe")
    saved.users.reset_password.assert_called_once_with("user-id")
    assert load_config()["token"] == "tok-123"


def test_own_name_drops_the_saved_token(invoke, saved):
    saved.users.me.return_value = {"id": "user-id"}
    result = invoke("users", "reset-password", "admin")
    assert result.exit_code == 0
    assert "new-pw" in result.output
    assert "acmeeh-admin login" in result.output
    assert load_config() == {"server_url": SERVER}


def test_without_a_user(invoke, saved):
    assert invoke("users", "reset-password").exit_code == 0
    saved.users.reset_password.assert_called_once_with()
    saved.resolve.user.assert_not_called()

"""CLI: users revoke-sessions."""

from __future__ import annotations

import pytest

from acmeeh_admin.cli.config import load_config, save_config

SERVER = "https://test.local"


@pytest.fixture
def saved(named):
    """A saved token which is the one the client uses (see the invoke fixture)."""
    named.token = "tok-123"
    named.users.revoke_sessions.return_value = {"id": "user-id", "username": "jdoe"}
    save_config({"server_url": SERVER, "token": "tok-123"})
    return named


def test_another_user(invoke, saved):
    saved.users.me.return_value = {"id": "someone-else"}
    result = invoke("users", "revoke-sessions", "jdoe")
    assert result.exit_code == 0
    assert "jdoe" in result.output
    assert "your own" not in result.output
    saved.resolve.user.assert_called_once_with("jdoe")
    saved.users.revoke_sessions.assert_called_once_with("user-id")
    assert load_config()["token"] == "tok-123"


@pytest.mark.parametrize("resolved", ["user-id", "USER-ID"])
def test_own_sessions_drop_the_saved_token(invoke, saved, resolved):
    saved.resolve.user.return_value = resolved
    saved.users.me.return_value = {"id": "user-id"}
    result = invoke("users", "revoke-sessions", "jdoe")
    assert result.exit_code == 0
    assert "your own sessions" in result.output
    assert load_config() == {"server_url": SERVER}


def test_own_sessions_keep_another_saved_token(invoke, saved):
    save_config({"server_url": SERVER, "token": "other"})
    saved.users.me.return_value = {"id": "user-id"}
    assert invoke("users", "revoke-sessions", "jdoe").exit_code == 0
    assert load_config()["token"] == "other"

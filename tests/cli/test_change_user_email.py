"""CLI: users update --email."""

from __future__ import annotations

NEW = "new@example.com"


def test_change(invoke, named):
    named.users.update.return_value = {"id": "user-id", "email": NEW}
    result = invoke("users", "update", "jdoe", "--email", NEW)
    assert result.exit_code == 0
    assert NEW in result.output
    named.users.update.assert_called_once_with("user-id", email=NEW)


def test_a_server_that_ignores_the_field_is_reported(invoke, named):
    named.users.update.return_value = {"id": "user-id", "email": "old@example.com"}
    result = invoke("users", "update", "jdoe", "--email", NEW)
    assert result.exit_code == 1
    assert "did not change the e-mail address" in result.output

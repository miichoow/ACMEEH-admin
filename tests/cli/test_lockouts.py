"""Tests for CLI login lockout commands."""

from __future__ import annotations

from acmeeh_admin import AcmeehAdminError


def test_list(invoke, mock_client):
    mock_client.lockouts.list.return_value = [
        {"key": "192.0.2.10:jdoe", "remaining_seconds": 641}
    ]
    result = invoke("lockouts", "list")
    assert result.exit_code == 0
    assert result.output.splitlines()[-1].split() == ["192.0.2.10:jdoe", "641"]


def test_clear(invoke, mock_client):
    result = invoke("lockouts", "clear", "192.0.2.10:jdoe")
    assert result.exit_code == 0
    assert "Lockout lifted." in result.output
    mock_client.lockouts.clear.assert_called_once_with("192.0.2.10:jdoe")


def test_clear_unknown_key(invoke, mock_client):
    mock_client.lockouts.clear.side_effect = AcmeehAdminError(404, "No lockout")
    result = invoke("lockouts", "clear", "x")
    assert result.exit_code == 1
    assert "Lockout lifted." not in result.output


def test_list_shows_long_keys_in_full(invoke, mock_client):
    # The key has to be copied into "lockouts clear".
    key = (
        "2001:db8:1234:5678:9abc:def0:1234:5678:" + "firstname.lastname@example.com" * 3
    )
    mock_client.lockouts.list.return_value = [{"key": key, "remaining_seconds": 641}]
    assert key in invoke("lockouts", "list").output

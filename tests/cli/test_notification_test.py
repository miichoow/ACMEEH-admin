"""CLI: notifications test."""

from __future__ import annotations

from acmeeh_admin import AcmeehAdminError


def test_sent(invoke, mock_client):
    mock_client.notifications.send_test.return_value = {"recipient": "me@example.com"}
    result = invoke("notifications", "test")
    assert result.exit_code == 0
    assert "me@example.com" in result.output


def test_failure(invoke, mock_client):
    mock_client.notifications.send_test.side_effect = AcmeehAdminError(
        502, "The test message could not be sent: refused"
    )
    result = invoke("notifications", "test")
    assert result.exit_code == 1
    assert "could not be sent: refused" in result.output

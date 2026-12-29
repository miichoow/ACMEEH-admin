"""CLI: notifications retry, with and without a notification."""

from __future__ import annotations

import pytest


@pytest.mark.parametrize(("status", "code"), [("sent", 0), ("failed", 1)])
def test_retry_one_reports_the_outcome(invoke, mock_client, status, code):
    mock_client.notifications.retry_one.return_value = {"id": "n1", "status": status}
    result = invoke("notifications", "retry", "n1")
    assert result.exit_code == code
    assert ("could not be sent" in result.output) is (code == 1)
    mock_client.notifications.retry_one.assert_called_once_with("n1")
    mock_client.notifications.retry.assert_not_called()


def test_retry_all(invoke, mock_client):
    mock_client.notifications.retry.return_value = {"retried": 5}
    result = invoke("notifications", "retry")
    assert result.exit_code == 0
    mock_client.notifications.retry_one.assert_not_called()

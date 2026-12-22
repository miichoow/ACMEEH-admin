"""``notifications list --status`` accepts only the server's statuses."""

from __future__ import annotations

import pytest


def test_unknown_status_is_a_usage_error(invoke, mock_client):
    result = invoke("notifications", "list", "--status", "bogus")
    assert result.exit_code == 2
    mock_client.notifications.list.assert_not_called()


@pytest.mark.parametrize("status", ["pending", "sent", "failed"])
def test_known_status(invoke, mock_client, status):
    mock_client.notifications.list.return_value = []
    assert invoke("notifications", "list", "--status", status).exit_code == 0

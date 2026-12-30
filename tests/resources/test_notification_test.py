"""Test message to the current user."""

from __future__ import annotations

import responses

from tests.conftest import ADMIN_PREFIX


def test_send_test(client, mocked_responses):
    body = {"recipient": "me@example.com"}
    mocked_responses.add(
        responses.POST, f"{ADMIN_PREFIX}/notifications/test", json=body
    )
    assert client.notifications.send_test() == body

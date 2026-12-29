"""Retry of a single notification."""

from __future__ import annotations

import pytest
import responses

from acmeeh_admin import AcmeehAdminError
from tests.conftest import ADMIN_PREFIX

URL = f"{ADMIN_PREFIX}/notifications/n1/retry"


def test_retry_one(client, mocked_responses):
    mocked_responses.add(responses.POST, URL, json={"id": "n1", "status": "sent"})
    assert client.notifications.retry_one("n1") == {"id": "n1", "status": "sent"}


def test_a_notification_that_did_not_fail(client, mocked_responses):
    mocked_responses.add(
        responses.POST, URL, json={"detail": "Only a failed one"}, status=409
    )
    with pytest.raises(AcmeehAdminError, match="Only a failed one"):
        client.notifications.retry_one("n1")

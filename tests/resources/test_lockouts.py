"""Tests for the admin login lockouts resource."""

from __future__ import annotations

import pytest
import responses

from tests.conftest import ADMIN_PREFIX

URL = f"{ADMIN_PREFIX}/login-lockouts"


def test_list(client, mocked_responses):
    lockouts = [{"key": "192.0.2.10:jdoe", "remaining_seconds": 641}]
    mocked_responses.add(responses.GET, URL, json=lockouts)
    assert client.lockouts.list() == lockouts


@pytest.mark.parametrize(
    ("key", "encoded"),
    [
        ("192.0.2.10:jdoe", "192.0.2.10%3Ajdoe"),
        ("2001:db8::1:jdoe", "2001%3Adb8%3A%3A1%3Ajdoe"),
        ("192.0.2.10:a//b", "192.0.2.10%3Aa%2F%2Fb"),
    ],
)
def test_clear_sends_the_key_as_one_segment(client, mocked_responses, key, encoded):
    mocked_responses.add(responses.DELETE, f"{URL}/{encoded}", status=204)
    assert client.lockouts.clear(key) is None
    assert mocked_responses.calls[0].request.url == f"{URL}/{encoded}"

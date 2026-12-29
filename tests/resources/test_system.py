"""Tests for the statistics and server state resource."""

from __future__ import annotations

import responses

from tests.conftest import ADMIN_PREFIX


def test_get_stats(client, mocked_responses):
    stats = {"accounts": {"valid": 2}, "certificates": {"total": 5}}
    mocked_responses.add(responses.GET, f"{ADMIN_PREFIX}/stats", json=stats)
    assert client.system.get_stats() == stats

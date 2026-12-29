"""Tests for the statistics and server state resource."""

from __future__ import annotations

import responses

from tests.conftest import ADMIN_PREFIX


def test_get_stats(client, mocked_responses):
    stats = {"accounts": {"valid": 2}, "certificates": {"total": 5}}
    mocked_responses.add(responses.GET, f"{ADMIN_PREFIX}/stats", json=stats)
    assert client.system.get_stats() == stats


def test_get_status(client, mocked_responses):
    status = {"version": "2.5.0", "ca": {"circuit_breaker": "closed"}}
    mocked_responses.add(responses.GET, f"{ADMIN_PREFIX}/system/status", json=status)
    assert client.system.get_status() == status

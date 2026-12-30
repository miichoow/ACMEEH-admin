"""Cancellation of an order."""

from __future__ import annotations

import json

import responses

from tests.conftest import ADMIN_PREFIX


def test_cancel(client, mocked_responses):
    order = {"id": "o1", "status": "invalid"}
    mocked_responses.add(responses.POST, f"{ADMIN_PREFIX}/orders/o1/cancel", json=order)
    assert client.orders.cancel("o1", description="INC-1") == order
    assert json.loads(mocked_responses.calls[0].request.body) == {
        "description": "INC-1"
    }


def test_cancel_without_a_description(client, mocked_responses):
    mocked_responses.add(responses.POST, f"{ADMIN_PREFIX}/orders/o1/cancel", json={})
    client.orders.cancel("o1")
    assert not mocked_responses.calls[0].request.body

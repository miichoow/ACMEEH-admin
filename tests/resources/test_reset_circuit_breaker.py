"""Reset of the CA circuit breaker."""

from __future__ import annotations

import json

import pytest
import responses

from tests.conftest import ADMIN_PREFIX


@pytest.mark.parametrize("body", [None, {"description": "CA is back"}])
def test_reset(client, mocked_responses, body):
    answer = {"previous_state": "open", "state": "closed"}
    mocked_responses.add(
        responses.POST, f"{ADMIN_PREFIX}/ca/circuit-breaker/reset", json=answer
    )
    assert client.ca.reset_circuit_breaker(**(body or {})) == answer
    sent = mocked_responses.calls[0].request.body
    assert (json.loads(sent) if sent else None) == body

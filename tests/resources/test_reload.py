"""Reload of the server configuration."""

from __future__ import annotations

import json

import pytest
import responses

from tests.conftest import ADMIN_PREFIX


@pytest.mark.parametrize("body", [None, {"description": "INC-1"}])
def test_reload(client, mocked_responses, body):
    answer = {"applied": [], "restart_required": ["database"]}
    mocked_responses.add(responses.POST, f"{ADMIN_PREFIX}/system/reload", json=answer)
    assert client.system.reload(**(body or {})) == answer
    sent = mocked_responses.calls[0].request.body
    assert (json.loads(sent) if sent else None) == body

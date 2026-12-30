"""Running configuration."""

from __future__ import annotations

import responses

from tests.conftest import ADMIN_PREFIX


def test_get_config(client, mocked_responses):
    body = {"settings": {}, "hidden": []}
    mocked_responses.add(responses.GET, f"{ADMIN_PREFIX}/system/config", json=body)
    assert client.system.get_config() == body

"""Certificate lookup by ID."""

from __future__ import annotations

import responses

from tests.conftest import ADMIN_PREFIX


def test_get_by_id(client, mocked_responses):
    cert = {"id": "c1", "serial_number": "0a"}
    mocked_responses.add(
        responses.GET, f"{ADMIN_PREFIX}/certificates/by-id/c1", json=cert
    )
    assert client.certificates.get_by_id("c1") == cert

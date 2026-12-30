"""Revocation of one certificate."""

from __future__ import annotations

import json

import pytest
import responses

from tests.conftest import ADMIN_PREFIX


@pytest.mark.parametrize(
    "body", [None, {"reason": 0}, {"reason": 4, "description": "INC-1"}]
)
def test_revoke(client, mocked_responses, body):
    cert = {"serial_number": "0a1b", "revoked_at": "2026-12-30T00:00:00+00:00"}
    mocked_responses.add(
        responses.POST, f"{ADMIN_PREFIX}/certificates/0a1b/revoke", json=cert
    )
    assert client.certificates.revoke("0a1b", **(body or {})) == cert
    sent = mocked_responses.calls[0].request.body
    assert (json.loads(sent) if sent else None) == body

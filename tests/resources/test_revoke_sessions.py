"""Revocation of the sessions of an admin user."""

from __future__ import annotations

import responses

from tests.conftest import ADMIN_PREFIX


def test_revoke_sessions(client, mocked_responses):
    mocked_responses.add(
        responses.POST,
        f"{ADMIN_PREFIX}/users/u1/revoke-sessions",
        json={"id": "u1", "enabled": True},
    )
    assert client.users.revoke_sessions("u1") == {"id": "u1", "enabled": True}

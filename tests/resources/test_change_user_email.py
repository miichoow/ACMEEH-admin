"""Change of the e-mail address of an admin user."""

from __future__ import annotations

import responses
from responses import matchers

from tests.conftest import ADMIN_PREFIX


def test_update_email(client, mocked_responses):
    mocked_responses.add(
        responses.PATCH,
        f"{ADMIN_PREFIX}/users/u1",
        json={"id": "u1", "email": "new@example.com"},
        match=[matchers.json_params_matcher({"email": "new@example.com"})],
    )
    user = client.users.update("u1", email="new@example.com")
    assert user["email"] == "new@example.com"

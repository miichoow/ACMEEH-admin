"""Password reset of the current user and of another one."""

from __future__ import annotations

import pytest
import responses

from tests.conftest import ADMIN_PREFIX


@pytest.mark.parametrize(
    ("args", "path"),
    [((), "/me/reset-password"), (("u1",), "/users/u1/reset-password")],
)
def test_reset_password(client, mocked_responses, args, path):
    body = {"id": "u1", "password": "new"}
    mocked_responses.add(responses.POST, ADMIN_PREFIX + path, json=body)
    assert client.users.reset_password(*args) == body

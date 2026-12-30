"""Check of a name against the rules of an account."""

from __future__ import annotations

import pytest
import responses
from responses import matchers

from tests.conftest import ADMIN_PREFIX


@pytest.mark.parametrize("extra", [{}, {"type": "dns"}])
def test_check_identifier(client, mocked_responses, extra):
    query = {"value": "*.example.com", **extra}
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/accounts/a1/check-identifier",
        json={"allowed": True, "problems": []},
        match=[matchers.query_param_matcher(query)],
    )
    result = client.accounts.check_identifier("a1", "*.example.com", **extra)
    assert result["allowed"] is True

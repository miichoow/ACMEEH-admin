"""Renewal of certificates requested through ARI."""

from __future__ import annotations

import pytest
import responses
from responses import matchers

from tests.conftest import ADMIN_PREFIX


@pytest.mark.parametrize(
    ("options", "sent"),
    [
        ({"dry_run": True}, {"dry_run": True}),
        (
            {"confirm_count": 120, "description": "New CA"},
            {"dry_run": False, "confirm_count": 120, "description": "New CA"},
        ),
    ],
)
def test_request_renewal(client, mocked_responses, options, sent):
    criteria = {"domain": "a.example"}
    mocked_responses.add(
        responses.POST,
        f"{ADMIN_PREFIX}/certificates/request-renewal",
        json={"requested": 120},
        match=[matchers.json_params_matcher({"filter": criteria, **sent})],
    )
    result = client.certificates.request_renewal(criteria, **options)
    assert result == {"requested": 120}

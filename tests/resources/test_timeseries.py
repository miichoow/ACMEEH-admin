"""Daily counts."""

from __future__ import annotations

import pytest
import responses
from responses import matchers

from tests.conftest import ADMIN_PREFIX


@pytest.mark.parametrize("query", [{}, {"since": "2026-01-01", "until": "2026-01-31"}])
def test_get_timeseries(client, mocked_responses, query):
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/stats/timeseries",
        json={"days": []},
        match=[matchers.query_param_matcher(query)],
    )
    assert client.system.get_timeseries(**query) == {"days": []}

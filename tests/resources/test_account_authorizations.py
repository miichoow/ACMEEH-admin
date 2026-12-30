"""Authorizations of an account."""

from __future__ import annotations

import responses
from responses import matchers

from tests.conftest import ADMIN_PREFIX

URL = f"{ADMIN_PREFIX}/accounts/a1/authorizations"


def add_page(rsps, rows, query, following=None):
    headers = {"Link": f'<{URL}?{following}>;rel="next"'} if following else {}
    rsps.add(
        responses.GET,
        URL,
        json=rows,
        headers=headers,
        match=[matchers.query_param_matcher(query)],
    )


def test_one_page(client, mocked_responses):
    query = {"status": "valid", "limit": "1", "offset": "2"}
    add_page(mocked_responses, [{"id": "z1"}], query, "limit=1&offset=3")
    rows = client.accounts.list_authorizations("a1", status="valid", limit=1, offset=2)
    assert rows == [{"id": "z1"}]


def test_every_page(client, mocked_responses):
    add_page(
        mocked_responses,
        [{"id": "z1"}],
        {"status": "valid", "limit": "1"},
        "status=valid&limit=1&offset=1",
    )
    add_page(
        mocked_responses,
        [{"id": "z2"}],
        {"status": "valid", "limit": "1", "offset": "1"},
    )
    rows = client.accounts.list_all_authorizations("a1", status="valid", limit=1)
    assert rows == [{"id": "z1"}, {"id": "z2"}]

"""Tests for the ACME orders resource."""

from __future__ import annotations

import responses
from responses import matchers

from tests.conftest import ADMIN_PREFIX

URL = f"{ADMIN_PREFIX}/orders"


def test_list_without_filters(client, mocked_responses):
    mocked_responses.add(
        responses.GET,
        URL,
        json=[{"id": "o1"}],
        match=[matchers.query_param_matcher({})],
    )
    assert client.orders.list() == [{"id": "o1"}]


def test_list_sends_every_filter(client, mocked_responses):
    filters = {
        "status": "invalid",
        "account_id": "a1",
        "domain": "www.example.com",
        "created_before": "2026-12-31",
        "created_after": "2026-12-01",
        "limit": 10,
        "offset": 0,
    }
    mocked_responses.add(
        responses.GET,
        URL,
        json=[],
        match=[matchers.query_param_matcher(filters)],
    )
    assert client.orders.list(**filters) == []


def test_list_all_follows_the_pages_with_the_filters(client, mocked_responses):
    mocked_responses.add(
        responses.GET,
        URL,
        json=[{"id": "o1"}],
        headers={"Link": f'<{URL}?status=invalid&limit=1&offset=1>;rel="next"'},
        match=[matchers.query_param_matcher({"status": "invalid", "limit": 1})],
    )
    mocked_responses.add(
        responses.GET,
        URL,
        json=[{"id": "o2"}],
        match=[
            matchers.query_param_matcher({"status": "invalid", "limit": 1, "offset": 1})
        ],
    )
    found = client.orders.list_all(status="invalid", limit=1)
    assert [o["id"] for o in found] == ["o1", "o2"]


def test_get(client, mocked_responses):
    order = {"id": "o1", "authorizations": []}
    mocked_responses.add(responses.GET, f"{URL}/o1", json=order)
    assert client.orders.get("o1") == order

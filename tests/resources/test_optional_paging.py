"""Listings that are complete by default and paged on request."""

from __future__ import annotations

import pytest
import responses
from responses import matchers

from tests.conftest import ADMIN_PREFIX

# path, method for one answer, method for every page, arguments
LISTINGS = [
    ("/eab", "eab.list", "eab.list_all", ()),
    (
        "/eab/e1/allowed-identifiers",
        "eab.list_identifiers",
        "eab.list_all_identifiers",
        ("e1",),
    ),
    ("/allowed-identifiers", "identifiers.list", "identifiers.list_all", ()),
    (
        "/accounts/a1/allowed-identifiers",
        "identifiers.list_for_account",
        "identifiers.list_all_for_account",
        ("a1",),
    ),
    ("/users", "users.list", "users.list_all", ()),
    ("/csr-profiles", "profiles.list", "profiles.list_all", ()),
    ("/login-lockouts", "lockouts.list", "lockouts.list_all", ()),
]
FILTERS = [
    (
        "/allowed-identifiers",
        "identifiers",
        {"type": "dns", "value": "example.com"},
        {"type": "dns", "value": "example.com"},
    ),
    (
        "/eab",
        "eab",
        {"kid": "web", "label": "prod", "revoked": False},
        {"kid": "web", "label": "prod", "revoked": "false"},
    ),
]


def find(client, name):
    resource, method = name.split(".")
    return getattr(getattr(client, resource), method)


def add_page(rsps, path, rows, query, following=None):
    url = ADMIN_PREFIX + path
    headers = {"Link": f'<{url}?{following}>;rel="next"'} if following else {}
    rsps.add(
        responses.GET,
        url,
        json=rows,
        headers=headers,
        match=[matchers.query_param_matcher(query)],
    )


@pytest.mark.parametrize(("path", "one", "every", "args"), LISTINGS)
def test_no_page_is_asked_by_default(client, mocked_responses, path, one, every, args):
    add_page(mocked_responses, path, [{"id": "1"}], {})
    assert find(client, one)(*args) == [{"id": "1"}]
    assert find(client, every)(*args) == [{"id": "1"}]


@pytest.mark.parametrize(("path", "one", "every", "args"), LISTINGS)
def test_pages(client, mocked_responses, path, one, every, args):
    first, second = {"limit": "1"}, {"limit": "1", "offset": "1"}
    add_page(mocked_responses, path, [{"id": "1"}], first, "limit=1&offset=1")
    add_page(mocked_responses, path, [{"id": "2"}], second)
    assert find(client, one)(*args, limit=1, offset=1) == [{"id": "2"}]
    assert find(client, every)(*args, limit=1) == [{"id": "1"}, {"id": "2"}]


@pytest.mark.parametrize(("path", "resource", "filters", "query"), FILTERS)
def test_filters(client, mocked_responses, path, resource, filters, query):
    add_page(mocked_responses, path, [{"id": "1"}], query)
    assert find(client, f"{resource}.list")(**filters) == [{"id": "1"}]
    assert find(client, f"{resource}.list_all")(**filters) == [{"id": "1"}]

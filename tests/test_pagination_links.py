"""The Link header decides the page, never the host the request goes to."""

from __future__ import annotations

import responses

from acmeeh_admin import AcmeehAdminClient
from acmeeh_admin._http import HttpSession
from acmeeh_admin._pagination import PaginatedIterator, parse_link_next_query

BASE = "https://acme.test"
# Sent with every full reading of the audit log, and kept in the links.
SINCE = "since=1970-01-01T00%3A00%3A00%2B00%3A00"


def _http():
    return HttpSession(BASE, token="tok", verify_ssl=False, api_prefix="/api")


class TestParseLinkNextQuery:
    def test_returns_only_the_query(self):
        header = '<http://internal:8443/api/items?cursor=abc&limit=2>;rel="next"'
        assert parse_link_next_query(header) == "cursor=abc&limit=2"

    def test_none_without_link(self):
        assert parse_link_next_query(None) is None
        assert parse_link_next_query("") is None

    def test_none_when_link_has_no_query(self):
        assert parse_link_next_query('<http://internal/api/items>;rel="next"') is None


class TestForeignLinkHost:
    def test_next_page_is_requested_from_the_configured_host(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/api/items",
            json=[{"id": 1}],
            headers={
                "Link": '<http://acmeeh:8443/api/items?cursor=p2&limit=1>;rel="next"'
            },
        )
        mocked_responses.add(
            responses.GET,
            f"{BASE}/api/items?cursor=p2&limit=1",
            json=[{"id": 2}],
        )
        items = PaginatedIterator(_http(), "/items").collect()
        assert [i["id"] for i in items] == [1, 2]
        assert {c.request.url.split("/api")[0] for c in mocked_responses.calls} == {
            BASE
        }

    def test_token_is_never_sent_to_another_host(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/api/items",
            json=[{"id": 1}],
            headers={"Link": '<http://evil.test/steal?cursor=p2>;rel="next"'},
        )
        mocked_responses.add(
            responses.GET, f"{BASE}/api/items?cursor=p2", json=[{"id": 2}]
        )
        PaginatedIterator(_http(), "/items").collect()
        assert all(c.request.url.startswith(BASE) for c in mocked_responses.calls)

    def test_base_url_with_a_path_prefix_is_kept(self, mocked_responses):
        http = HttpSession(f"{BASE}/acmeeh", token="tok", api_prefix="/api")
        mocked_responses.add(
            responses.GET,
            f"{BASE}/acmeeh/api/items",
            json=[{"id": 1}],
            headers={"Link": '<http://acmeeh:8443/api/items?offset=1>;rel="next"'},
        )
        mocked_responses.add(
            responses.GET, f"{BASE}/acmeeh/api/items?offset=1", json=[{"id": 2}]
        )
        assert len(PaginatedIterator(http, "/items").collect()) == 2

    def test_filters_of_the_first_request_survive_in_the_link_query(
        self, mocked_responses
    ):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/api/items?status=valid&limit=1",
            json=[{"id": 1}],
            headers={
                "Link": '<http://internal/api/items?status=valid&limit=1&offset=1>;rel="next"'
            },
        )
        mocked_responses.add(
            responses.GET,
            f"{BASE}/api/items?status=valid&limit=1&offset=1",
            json=[{"id": 2}],
        )
        items = PaginatedIterator(
            _http(), "/items", params={"status": "valid", "limit": 1}
        ).collect()
        assert len(items) == 2


class TestLoopGuard:
    def test_a_link_repeating_its_own_query_stops_iteration(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/api/items",
            json=[{"id": 1}],
            headers={"Link": '<http://x/api/items?cursor=p2>;rel="next"'},
        )
        mocked_responses.add(
            responses.GET,
            f"{BASE}/api/items?cursor=p2",
            json=[{"id": 2}],
            headers={"Link": '<http://x/api/items?cursor=p2>;rel="next"'},
        )
        items = PaginatedIterator(_http(), "/items").collect()
        assert [i["id"] for i in items] == [1, 2]

    def test_a_link_without_query_ends_iteration(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/api/items",
            json=[{"id": 1}],
            headers={"Link": '<http://x/api/items>;rel="next"'},
        )
        assert len(PaginatedIterator(_http(), "/items").collect()) == 1


class TestListAllThroughAProxy:
    def test_audit_list_all_follows_pages_behind_a_proxy(self, mocked_responses):
        client = AcmeehAdminClient(BASE, token="tok")
        mocked_responses.add(
            responses.GET,
            f"{BASE}/api/audit-log?limit=1&{SINCE}",
            json=[{"id": "a"}],
            headers={
                "Link": f'<http://acmeeh:8443/api/audit-log?cursor=c1&limit=1&{SINCE}>;rel="next"'
            },
        )
        mocked_responses.add(
            responses.GET,
            f"{BASE}/api/audit-log?cursor=c1&limit=1&{SINCE}",
            json=[{"id": "b"}],
        )
        assert [e["id"] for e in client.audit.list_all(limit=1)] == ["a", "b"]

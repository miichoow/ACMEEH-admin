"""Tests for PaginatedIterator."""

from __future__ import annotations

import pytest
import requests
import responses

from acmeeh_admin._http import HttpSession
from acmeeh_admin._pagination import PaginatedIterator
from acmeeh_admin.exceptions import (
    AcmeehAdminError,
    AcmeehAuthenticationError,
    AcmeehConnectionError,
)

BASE = "https://acme.test"


def _http():
    return HttpSession(BASE, token="tok", verify_ssl=False, api_prefix="")


class TestPaginatedIterator:
    def test_single_page(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items",
            json=[{"id": 1}, {"id": 2}],
        )
        items = PaginatedIterator(_http(), "/items").collect()
        assert items == [{"id": 1}, {"id": 2}]

    def test_makes_no_request_other_than_the_listing(self, mocked_responses):
        """Regression: a stray ``GET <base>/api`` used to be sent first and 404."""
        mocked_responses.add(responses.GET, f"{BASE}/items", json=[{"id": 1}])
        PaginatedIterator(_http(), "/items").collect()
        assert [c.request.url for c in mocked_responses.calls] == [f"{BASE}/items"]

    def test_uses_api_prefix(self, mocked_responses):
        mocked_responses.add(responses.GET, f"{BASE}/api/items", json=[{"id": 1}])
        http = HttpSession(BASE, token="tok", verify_ssl=False)
        assert PaginatedIterator(http, "/items").collect() == [{"id": 1}]

    def test_multiple_pages(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items",
            json=[{"id": 1}],
            headers={"Link": f'<{BASE}/items?cursor=p2>;rel="next"'},
        )
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items?cursor=p2",
            json=[{"id": 2}],
        )
        items = PaginatedIterator(_http(), "/items").collect()
        assert [i["id"] for i in items] == [1, 2]

    def test_three_pages(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items",
            json=[{"id": 1}],
            headers={"Link": f'<{BASE}/items?cursor=p2>;rel="next"'},
        )
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items?cursor=p2",
            json=[{"id": 2}],
            headers={"Link": f'<{BASE}/items?cursor=p3>;rel="next"'},
        )
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items?cursor=p3",
            json=[{"id": 3}],
        )
        items = PaginatedIterator(_http(), "/items").collect()
        assert [i["id"] for i in items] == [1, 2, 3]

    def test_empty_first_page(self, mocked_responses):
        mocked_responses.add(responses.GET, f"{BASE}/items", json=[])
        assert PaginatedIterator(_http(), "/items").collect() == []

    def test_empty_page_stops_even_with_next_link(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items",
            json=[],
            headers={"Link": f'<{BASE}/items?cursor=p2>;rel="next"'},
        )
        assert PaginatedIterator(_http(), "/items").collect() == []

    def test_params_only_sent_on_first_request(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items",
            json=[{"id": 1}],
            headers={"Link": f'<{BASE}/items?limit=10&offset=10>;rel="next"'},
        )
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items?limit=10&offset=10",
            json=[{"id": 2}],
        )
        PaginatedIterator(_http(), "/items", params={"limit": 10}).collect()
        first, second = (c.request.url for c in mocked_responses.calls)
        assert first == f"{BASE}/items?limit=10"
        assert second == f"{BASE}/items?limit=10&offset=10"

    def test_sends_bearer_token_on_every_page(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items",
            json=[{"id": 1}],
            headers={"Link": f'<{BASE}/items?cursor=p2>;rel="next"'},
        )
        mocked_responses.add(responses.GET, f"{BASE}/items?cursor=p2", json=[{"id": 2}])
        PaginatedIterator(_http(), "/items").collect()
        assert all(
            c.request.headers["Authorization"] == "Bearer tok"
            for c in mocked_responses.calls
        )

    def test_iter_protocol(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items",
            json=[{"id": 1}],
            headers={"Link": f'<{BASE}/items?cursor=p2>;rel="next"'},
        )
        mocked_responses.add(responses.GET, f"{BASE}/items?cursor=p2", json=[{"id": 2}])
        pages = list(PaginatedIterator(_http(), "/items"))
        assert pages == [[{"id": 1}], [{"id": 2}]]

    def test_exhausted_iterator_stays_exhausted(self, mocked_responses):
        mocked_responses.add(responses.GET, f"{BASE}/items", json=[{"id": 1}])
        it = PaginatedIterator(_http(), "/items")
        assert it.collect() == [{"id": 1}]
        assert it.collect() == []


class TestPaginatedIteratorErrors:
    def test_http_error_on_first_page(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items",
            status=403,
            json={"detail": "nope"},
            content_type="application/problem+json",
        )
        with pytest.raises(AcmeehAuthenticationError) as exc:
            PaginatedIterator(_http(), "/items").collect()
        assert exc.value.status_code == 403

    def test_http_error_on_later_page(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items",
            json=[{"id": 1}],
            headers={"Link": f'<{BASE}/items?cursor=p2>;rel="next"'},
        )
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items?cursor=p2",
            status=500,
            json={"detail": "boom"},
            content_type="application/problem+json",
        )
        with pytest.raises(AcmeehAdminError) as exc:
            PaginatedIterator(_http(), "/items").collect()
        assert exc.value.status_code == 500

    def test_timeout_is_wrapped(self, mocked_responses):
        mocked_responses.add(
            responses.GET, f"{BASE}/items", body=requests.ReadTimeout("slow")
        )
        with pytest.raises(AcmeehConnectionError, match="timed out"):
            PaginatedIterator(_http(), "/items").collect()

    def test_timeout_on_later_page_is_wrapped(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items",
            json=[{"id": 1}],
            headers={"Link": f'<{BASE}/items?cursor=p2>;rel="next"'},
        )
        mocked_responses.add(
            responses.GET,
            f"{BASE}/items?cursor=p2",
            body=requests.ReadTimeout("slow"),
        )
        with pytest.raises(AcmeehConnectionError):
            PaginatedIterator(_http(), "/items").collect()

    def test_connection_error_is_wrapped(self, mocked_responses):
        mocked_responses.add(
            responses.GET, f"{BASE}/items", body=requests.ConnectionError("down")
        )
        with pytest.raises(AcmeehConnectionError, match="Cannot connect"):
            PaginatedIterator(_http(), "/items").collect()

"""Library: the nonce audit."""

from __future__ import annotations

import responses
from responses import matchers

from tests.conftest import ADMIN_PREFIX

URL = f"{ADMIN_PREFIX}/nonce-audit"
FILTERS = {"nonce": "n1", "client_ip": "192.0.2.1", "since": "2026-12-01"}


@responses.activate
def test_nonces(client):
    responses.add(
        responses.GET,
        URL,
        json=[{"nonce": "n1"}],
        match=[
            matchers.query_param_matcher({**FILTERS, "limit": "1", "offset": "2"}),
        ],
    )
    assert client.audit.nonces(**FILTERS, limit=1, offset=2) == [{"nonce": "n1"}]


@responses.activate
def test_nonces_all_follows_the_pages(client):
    responses.add(
        responses.GET,
        URL,
        json=[{"nonce": "n1"}],
        headers={"Link": f'<{URL}?client_ip=a&limit=1&offset=1>; rel="next"'},
        match=[matchers.query_param_matcher({"client_ip": "a", "limit": "1"})],
    )
    responses.add(
        responses.GET,
        URL,
        json=[{"nonce": "n2"}],
        match=[
            matchers.query_param_matcher(
                {"client_ip": "a", "limit": "1", "offset": "1"}
            )
        ],
    )
    nonces = client.audit.nonces_all(client_ip="a", limit=1)
    assert [n["nonce"] for n in nonces] == ["n1", "n2"]

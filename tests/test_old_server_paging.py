"""Listings are complete on ACMEEH before 2.3, whose next links are wrong.

Its links carry a cursor that the listings ignore, and none of the filters.
"""

from __future__ import annotations

import json
from urllib.parse import parse_qs, urlsplit

import pytest
import responses

from tests.conftest import ADMIN_PREFIX

BAD_LINK = {"Link": '<http://old/api/x?cursor=abc&limit=2>;rel="next"'}


def query(request):
    return {k: v[0] for k, v in parse_qs(urlsplit(request.url).query).items()}


def serve_offset_listing(rsps, path, rows, key):
    def reply(request):
        q = query(request)
        found = [r for r in rows if key not in q or r[key] == q[key]]
        start, limit = int(q.get("offset", 0)), int(q.get("limit", 2))
        more = len(found) > start + limit
        return 200, BAD_LINK if more else {}, json.dumps(found[start : start + limit])

    rsps.add_callback(responses.GET, f"{ADMIN_PREFIX}{path}", callback=reply)


@pytest.mark.parametrize("limit", [None, 2, 3])
@pytest.mark.parametrize(
    ("path", "key", "fetch"),
    [
        ("/accounts", "status", lambda c, **kw: c.accounts.list_all(**kw)),
        ("/certificates", "status", lambda c, **kw: c.certificates.search_all(**kw)),
        ("/notifications", "status", lambda c, **kw: c.notifications.list_all(**kw)),
    ],
)
def test_offset_listing_is_complete(client, mocked_responses, path, key, fetch, limit):
    rows = [{"id": i, key: "a" if i % 4 else "b"} for i in range(11)]
    serve_offset_listing(mocked_responses, path, rows, key)
    assert fetch(client, limit=limit) == rows
    assert fetch(client, status="a", limit=limit) == [r for r in rows if r[key] == "a"]


def test_starting_offset_is_kept(client, mocked_responses):
    rows = [{"id": i, "status": "a"} for i in range(9)]
    serve_offset_listing(mocked_responses, "/certificates", rows, "status")
    assert client.certificates.search_all(offset=3) == rows[3:]

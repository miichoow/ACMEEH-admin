"""The audit log is complete on ACMEEH before 2.3, whose next link is wrong.

The link loses the filters, and its cursor only applies to the newest entries.
"""

from __future__ import annotations

import json
from urllib.parse import parse_qs, urlsplit

import pytest
import responses

from acmeeh_admin import AcmeehAdminError
from tests.conftest import ADMIN_PREFIX

BAD_LINK = {"Link": '<http://old/api/x?cursor=abc&limit=2>;rel="next"'}


def query(request):
    return {k: v[0] for k, v in parse_qs(urlsplit(request.url).query).items()}


def entry(number, second, user="u1"):
    return {
        "id": f"e{number}",
        "user_id": user,
        "created_at": f"2026-01-01T00:00:{second:02d}+00:00",
    }


def serve_old_audit_log(rsps, rows, max_limit=1000):
    """Newest first; the cursor is useless, so only ``until`` reaches old entries."""

    def reply(request):
        q = query(request)
        limit = int(q.get("limit", 2))
        if limit > max_limit:
            problem = {"Content-Type": "application/problem+json"}
            return 400, problem, json.dumps({"detail": "'limit' must not exceed"})
        found = [
            r
            for r in rows
            if q.get("user_id", r["user_id"]) == r["user_id"]
            and r["created_at"] <= q.get("until", "9")
        ]
        assert "cursor" not in q
        return 200, BAD_LINK if len(found) > limit else {}, json.dumps(found[:limit])

    rsps.add_callback(responses.GET, f"{ADMIN_PREFIX}/audit-log", callback=reply)


@pytest.mark.parametrize("limit", [None, 1, 2, 3, 50])
def test_audit_log_is_complete(client, mocked_responses, limit):
    # Entries 3 to 6 share a timestamp: more than one page of them.
    seconds = [9, 8, 7, 5, 5, 5, 5, 4, 3, 2]
    rows = [entry(i, s, "u2" if i % 3 == 2 else "u1") for i, s in enumerate(seconds)]
    serve_old_audit_log(mocked_responses, rows)
    assert client.audit.list_all(limit=limit) == rows
    assert client.audit.list_all(limit=limit, user_id="u1") == [
        r for r in rows if r["user_id"] == "u1"
    ]


def test_audit_log_is_never_cut_silently(client, mocked_responses):
    rows = [entry(i, 5) for i in range(9)]
    serve_old_audit_log(mocked_responses, rows, max_limit=4)
    with pytest.raises(AcmeehAdminError, match="must not exceed"):
        client.audit.list_all(limit=2)


def test_recent_server_link_is_followed(client, mocked_responses):
    def reply(request):
        q = query(request)
        if "cursor" in q:
            assert "until" not in q
            return 200, {}, json.dumps([entry(2, 1)])
        kept = f"since={q['since'].replace('+', '%2B')}&user_id={q['user_id']}"
        link = {"Link": f'<http://new/api/audit-log?cursor=c&{kept}>;rel="next"'}
        return 200, link, json.dumps([entry(1, 2)])

    mocked_responses.add_callback(
        responses.GET, f"{ADMIN_PREFIX}/audit-log", callback=reply
    )
    assert [e["id"] for e in client.audit.list_all(user_id="u1")] == ["e1", "e2"]
    assert len(mocked_responses.calls) == 2
    assert query(mocked_responses.calls[1].request)["user_id"] == "u1"


def test_server_that_repeats_a_page_does_not_loop(client, mocked_responses):
    kept = "since=1970-01-01T00%3A00%3A00%2B00%3A00"
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/audit-log",
        json=[entry(1, 1)],
        headers={"Link": f'<http://new/api/audit-log?cursor=c&{kept}>;rel="next"'},
    )
    assert client.audit.list_all() == [entry(1, 1)]
    assert len(mocked_responses.calls) == 2


def test_blank_lines_of_an_export_are_skipped(client, mocked_responses):
    mocked_responses.add(
        responses.POST,
        f"{ADMIN_PREFIX}/audit-log/export",
        body='{"id":"1"}\n\n{"id":"2"}\n',
    )
    assert client.audit.export() == [{"id": "1"}, {"id": "2"}]

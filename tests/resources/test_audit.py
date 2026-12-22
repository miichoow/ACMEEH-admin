"""Tests for audit resource."""

from __future__ import annotations

import responses

from tests.conftest import ADMIN_PREFIX

ENTRY = {
    "id": "550e8400-e29b-41d4-a716-446655440010",
    "action": "create_user",
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "timestamp": "2025-01-01T00:00:00Z",
    "details": {},
}


class TestListAudit:
    @responses.activate
    def test_list(self, client):
        responses.add(
            responses.GET,
            f"{ADMIN_PREFIX}/audit-log",
            json=[ENTRY],
        )
        result = client.audit.list()
        assert len(result) == 1
        assert result[0]["action"] == "create_user"

    @responses.activate
    def test_list_with_filters(self, client):
        responses.add(
            responses.GET,
            f"{ADMIN_PREFIX}/audit-log",
            json=[ENTRY],
        )
        result = client.audit.list(action="create_user", limit=10)
        assert len(result) == 1


class TestExportAudit:
    @responses.activate
    def test_export(self, client):
        ndjson = '{"id":"1","action":"login"}\n{"id":"2","action":"logout"}\n'
        responses.add(
            responses.POST,
            f"{ADMIN_PREFIX}/audit-log/export",
            body=ndjson,
            content_type="application/x-ndjson",
        )
        result = client.audit.export()
        assert len(result) == 2
        assert result[0]["action"] == "login"


class TestListPage:
    @responses.activate
    def test_returns_entries_and_next_cursor(self, client):
        responses.add(
            responses.GET,
            f"{ADMIN_PREFIX}/audit-log",
            json=[ENTRY],
            headers={
                "Link": '<http://internal:8443/api/audit-log?cursor=ABC_-d&limit=1>;rel="next"'
            },
        )
        entries, cursor = client.audit.list_page(limit=1)
        assert entries == [ENTRY]
        assert cursor == "ABC_-d"

    @responses.activate
    def test_cursor_is_none_on_the_last_page(self, client):
        responses.add(responses.GET, f"{ADMIN_PREFIX}/audit-log", json=[ENTRY])
        assert client.audit.list_page()[1] is None

    @responses.activate
    def test_cursor_can_be_fed_back_to_get_the_next_page(self, client):
        responses.add(
            responses.GET,
            f"{ADMIN_PREFIX}/audit-log?limit=1",
            json=[ENTRY],
            headers={"Link": '<http://x/api/audit-log?cursor=NEXT&limit=1>;rel="next"'},
        )
        responses.add(
            responses.GET,
            f"{ADMIN_PREFIX}/audit-log?limit=1&cursor=NEXT&action=login",
            json=[{**ENTRY, "id": "second"}],
        )
        _, cursor = client.audit.list_page(limit=1)
        entries, cursor2 = client.audit.list_page(
            limit=1, cursor=cursor, action="login"
        )
        assert entries[0]["id"] == "second"
        assert cursor2 is None

    @responses.activate
    def test_list_still_returns_only_the_entries(self, client):
        responses.add(
            responses.GET,
            f"{ADMIN_PREFIX}/audit-log",
            json=[ENTRY],
            headers={"Link": '<http://x/api/audit-log?cursor=NEXT>;rel="next"'},
        )
        assert client.audit.list() == [ENTRY]

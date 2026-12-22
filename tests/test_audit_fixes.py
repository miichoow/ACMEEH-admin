"""Regression tests for library behaviour fixed after auditing against ACMEEH v2.4.1."""

from __future__ import annotations

import json

import pytest
import requests
import responses

from acmeeh_admin import AcmeehAdminClient
from acmeeh_admin.exceptions import AcmeehConnectionError

BASE = "https://acme.test"
API = f"{BASE}/api"


@pytest.fixture
def client():
    return AcmeehAdminClient(BASE, token="tok", verify_ssl=False)


def _next(url):
    return {"Link": f'<{url}>;rel="next"'}


class TestStreamingErrors:
    @pytest.mark.parametrize(
        ("exc", "message"),
        [
            (requests.ReadTimeout("slow"), "timed out"),
            (requests.ConnectTimeout("slow"), "timed out"),
            (requests.ConnectionError("down"), "Cannot connect"),
        ],
    )
    def test_export_wraps_transport_errors(
        self, client, mocked_responses, exc, message
    ):
        mocked_responses.add(responses.POST, f"{API}/audit-log/export", body=exc)
        with pytest.raises(AcmeehConnectionError, match=message):
            client.audit.export()

    def test_other_requests_exceptions_are_wrapped(self, client, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{API}/users",
            body=requests.exceptions.ChunkedEncodingError("x"),
        )
        with pytest.raises(AcmeehConnectionError):
            client.users.list()


class TestBulkRevokeConfirmCount:
    def test_sent_when_given(self, client, mocked_responses):
        mocked_responses.add(
            responses.POST, f"{API}/certificates/bulk-revoke", json={"revoked": 120}
        )
        client.certificates.bulk_revoke(
            {"account_id": "a"}, reason=4, confirm_count=120
        )
        body = json.loads(mocked_responses.calls[0].request.body)
        assert body == {
            "filter": {"account_id": "a"},
            "dry_run": False,
            "reason": 4,
            "confirm_count": 120,
        }

    def test_omitted_by_default(self, client, mocked_responses):
        mocked_responses.add(responses.POST, f"{API}/certificates/bulk-revoke", json={})
        client.certificates.bulk_revoke({"domain": "x"})
        assert "confirm_count" not in json.loads(mocked_responses.calls[0].request.body)

    def test_zero_is_sent(self, client, mocked_responses):
        mocked_responses.add(responses.POST, f"{API}/certificates/bulk-revoke", json={})
        client.certificates.bulk_revoke({"domain": "x"}, confirm_count=0)
        assert json.loads(mocked_responses.calls[0].request.body)["confirm_count"] == 0


class TestListAll:
    def test_certificates_search_all_follows_links(self, client, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{API}/certificates",
            json=[{"serial_number": "1"}],
            headers=_next(f"{API}/certificates?status=active&limit=1&offset=1"),
        )
        mocked_responses.add(
            responses.GET,
            f"{API}/certificates?status=active&limit=1&offset=1",
            json=[{"serial_number": "2"}],
        )
        result = client.certificates.search_all(status="active", limit=1, domain=None)
        assert [c["serial_number"] for c in result] == ["1", "2"]
        assert "domain" not in mocked_responses.calls[0].request.url

    def test_accounts_list_all_converts_eab_only(self, client, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{API}/accounts",
            json=[{"id": "a"}],
            headers=_next(f"{API}/accounts?eab_only=true&limit=1&offset=1"),
        )
        mocked_responses.add(
            responses.GET,
            f"{API}/accounts?eab_only=true&limit=1&offset=1",
            json=[{"id": "b"}],
        )
        result = client.accounts.list_all(eab_only=True, limit=1)
        assert [a["id"] for a in result] == ["a", "b"]
        assert "eab_only=true" in mocked_responses.calls[0].request.url

    def test_accounts_list_still_single_page(self, client, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{API}/accounts",
            json=[{"id": "a"}],
            headers=_next(f"{API}/accounts?offset=1"),
        )
        assert client.accounts.list(status="valid", offset=0) == [{"id": "a"}]
        assert len(mocked_responses.calls) == 1
        assert "status=valid" in mocked_responses.calls[0].request.url
        assert "offset=0" in mocked_responses.calls[0].request.url

    def test_notifications_list_all(self, client, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{API}/notifications",
            json=[{"id": "1"}],
            headers=_next(f"{API}/notifications?status=failed&limit=1&offset=1"),
        )
        mocked_responses.add(
            responses.GET,
            f"{API}/notifications?status=failed&limit=1&offset=1",
            json=[{"id": "2"}],
        )
        result = client.notifications.list_all(status="failed", limit=1)
        assert [n["id"] for n in result] == ["1", "2"]

    def test_audit_list_all_end_to_end(self, client, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{API}/audit-log",
            json=[{"id": "1"}],
            headers=_next(
                f"{API}/audit-log?cursor=abc&limit=1&action=login&since=1970-01-01T00:00:00%2B00:00"
            ),
        )
        mocked_responses.add(
            responses.GET,
            f"{API}/audit-log?cursor=abc&limit=1&action=login&since=1970-01-01T00:00:00%2B00:00",
            json=[{"id": "2"}],
        )
        result = client.audit.list_all(limit=1, action="login")
        assert [e["id"] for e in result] == ["1", "2"]
        assert [c.request.url.split("?")[0] for c in mocked_responses.calls] == [
            f"{API}/audit-log"
        ] * 2

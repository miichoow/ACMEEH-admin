"""Certificate filters are sent as they are."""

from __future__ import annotations

import responses
from responses import matchers

from tests.conftest import ADMIN_PREFIX


def test_search_filters(client, mocked_responses):
    filters = {
        "public_key_fingerprint": "ab" * 32,
        "eab_kid": "web-01",
        "issued_before": "2027-01-01",
        "issued_after": "2026-12-01",
    }
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/certificates",
        json=[{"serial_number": "0a"}],
        match=[matchers.query_param_matcher(filters)],
    )
    found = client.certificates.search(**filters, domain=None)
    assert found == [{"serial_number": "0a"}]


def test_bulk_revoke_by_public_key(client, mocked_responses):
    body = {"filter": {"public_key_fingerprint": "ab" * 32}, "dry_run": True}
    mocked_responses.add(
        responses.POST,
        f"{ADMIN_PREFIX}/certificates/bulk-revoke",
        json={"matching_certificates": 2},
        match=[matchers.json_params_matcher(body)],
    )
    result = client.certificates.bulk_revoke(body["filter"], dry_run=True)
    assert result == {"matching_certificates": 2}

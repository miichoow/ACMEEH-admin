"""An audit export cut by the server is reported, not silently accepted."""

from __future__ import annotations

import json
import warnings

import pytest
import responses

from acmeeh_admin import AcmeehExportTruncatedWarning
from tests.conftest import ADMIN_PREFIX

ENTRIES = [{"id": str(i), "action": "login"} for i in range(3)]
NDJSON = "".join(json.dumps(e) + "\n" for e in ENTRIES)


def _add(rsps, headers=None):
    rsps.add(
        responses.POST,
        f"{ADMIN_PREFIX}/audit-log/export",
        body=NDJSON,
        content_type="application/x-ndjson",
        headers=headers or {},
    )


def test_truncated_export_warns_with_the_limit(client, mocked_responses):
    _add(mocked_responses, {"X-Export-Truncated": "true", "X-Export-Limit": "10000"})
    with pytest.warns(AcmeehExportTruncatedWarning, match="10000 entries"):
        entries = client.audit.export()
    assert entries == ENTRIES


def test_truncated_export_without_limit_header_still_warns(client, mocked_responses):
    _add(mocked_responses, {"X-Export-Truncated": "true"})
    with pytest.warns(AcmeehExportTruncatedWarning, match="server's cap"):
        client.audit.export()


def test_complete_export_does_not_warn(client, mocked_responses):
    _add(mocked_responses)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert client.audit.export() == ENTRIES


def test_header_false_does_not_warn(client, mocked_responses):
    _add(mocked_responses, {"X-Export-Truncated": "false"})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        client.audit.export()

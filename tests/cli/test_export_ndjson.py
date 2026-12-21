"""``audit export`` writes NDJSON to stdout."""

from __future__ import annotations

import json

import pytest

ENTRIES = [{"id": "1", "details": {"a": "\u00e9\n"}}, {"id": "2", "details": None}]


@pytest.mark.parametrize("fmt", ["table", "json"])
def test_stdout_is_ndjson(invoke, mock_client, fmt):
    mock_client.audit.export.return_value = ENTRIES
    result = invoke("--format", fmt, "audit", "export")
    assert [json.loads(line) for line in result.stdout.splitlines()] == ENTRIES


def test_empty_export_writes_nothing(invoke, mock_client):
    mock_client.audit.export.return_value = []
    assert invoke("audit", "export").stdout == ""

"""Tests for CLI statistics and server state commands."""

from __future__ import annotations

import json

STATS = {"accounts": {"valid": 2}, "certificates": {"expiring_7_days": 4}}


def test_stats_table_has_one_value_per_line(invoke, mock_client):
    mock_client.system.get_stats.return_value = STATS
    result = invoke("system", "stats")
    assert result.exit_code == 0
    lines = [line.split() for line in result.output.splitlines()]
    assert lines == [["accounts.valid", "2"], ["certificates.expiring_7_days", "4"]]


def test_stats_json_is_the_server_answer(invoke, mock_client):
    mock_client.system.get_stats.return_value = STATS
    result = invoke("--format", "json", "system", "stats")
    assert json.loads(result.output) == STATS

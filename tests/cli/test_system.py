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


STATUS = {
    "version": "2.5.0",
    "ca": {"backend": "internal", "circuit_breaker": "open"},
    "workers": {"cleanup_worker": "running"},
}


def test_status_table(invoke, mock_client):
    mock_client.system.get_status.return_value = STATUS
    result = invoke("system", "status")
    assert result.exit_code == 0
    lines = [line.split() for line in result.output.splitlines()]
    assert ["version", "2.5.0"] in lines
    assert ["ca.circuit_breaker", "open"] in lines
    assert ["workers.cleanup_worker", "running"] in lines


def test_status_table_shows_the_hooks_apart(invoke, mock_client):
    hook = {
        "class": "mycompany.hooks.CmdbHook",
        "events": ["certificate.issuance", "certificate.revocation", "order.creation"],
        "dispatched": 42,
        "errors": 1,
    }
    hooks = {"dispatched": 42, "errors": 1, "loaded": [hook]}
    mock_client.system.get_status.return_value = {**STATUS, "hooks": hooks}
    result = invoke("system", "status")
    assert result.exit_code == 0
    lines = [line.split() for line in result.output.splitlines()]
    assert ["hooks.errors", "1"] in lines
    assert "hooks.loaded" not in result.output
    assert lines[-1] == [
        "mycompany.hooks.CmdbHook",
        "42",
        "1",
        "certificate.issuance,",
        "certificate.revocation,",
        "order.creation",
    ]


def test_status_json_is_the_server_answer(invoke, mock_client):
    mock_client.system.get_status.return_value = STATUS
    result = invoke("--format", "json", "system", "status")
    assert json.loads(result.output) == STATUS

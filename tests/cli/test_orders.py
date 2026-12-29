"""Tests for CLI ACME order commands."""

from __future__ import annotations

import json

import pytest

NO_FILTER = {
    "status": None,
    "account_id": None,
    "domain": None,
    "created_before": None,
    "created_after": None,
    "limit": None,
}
ORDER = {
    "id": "o1",
    "account_id": "a1",
    "status": "invalid",
    "identifiers": [
        {"type": "dns", "value": "www.example.com"},
        {"type": "ip", "value": "192.0.2.1"},
    ],
    "created_at": "2026-12-28T09:00:00+00:00",
}


def test_list_shows_the_names(invoke, mock_client):
    mock_client.orders.list.return_value = [ORDER]
    result = invoke("orders", "list")
    assert result.exit_code == 0
    assert "www.example.com, 192.0.2.1" in result.output
    mock_client.orders.list.assert_called_once_with(offset=None, **NO_FILTER)


def test_list_json_is_the_server_answer(invoke, mock_client):
    mock_client.orders.list.return_value = [ORDER]
    assert json.loads(invoke("--format", "json", "orders", "list").output) == [ORDER]


def test_list_passes_the_filters_and_resolves_the_account(invoke, named):
    named.orders.list.return_value = []
    result = invoke(
        *("orders", "list", "--status", "invalid", "--account-id", "web"),
        *("--domain", "a.example", "--created-after", "2026-12-01"),
        *("--created-before", "2026-12-31", "--limit", "5", "--offset", "10"),
    )
    assert result.exit_code == 0
    named.resolve.account.assert_called_once_with("web")
    named.orders.list.assert_called_once_with(
        status="invalid",
        account_id="account-id",
        domain="a.example",
        created_after="2026-12-01",
        created_before="2026-12-31",
        limit=5,
        offset=10,
    )


def test_list_all(invoke, mock_client):
    mock_client.orders.list_all.return_value = [ORDER]
    assert invoke("orders", "list", "--all").exit_code == 0
    mock_client.orders.list_all.assert_called_once_with(**NO_FILTER)


@pytest.mark.parametrize("args", [("--all", "--offset", "1"), ("--status", "expired")])
def test_list_usage_errors(invoke, mock_client, args):
    assert invoke("orders", "list", *args).exit_code == 2
    mock_client.orders.list.assert_not_called()


def _challenge(kind="http-01", status="invalid", error=None):
    return {
        "type": kind,
        "status": status,
        "error": error,
        "retry_count": 3,
        "updated_at": "2026-12-28T09:01:12+00:00",
    }


def _detail(*challenges, name="www.example.com", wildcard=False):
    authz = {
        "identifier": {"type": "dns", "value": name},
        "status": "invalid",
        "wildcard": wildcard,
        "challenges": list(challenges),
    }
    return {**ORDER, "authorizations": [authz]}


def test_get_explains_the_failure_in_full(invoke, mock_client):
    long_reason = "Connection refused by 192.0.2.10 " + "x" * 80
    mock_client.orders.get.return_value = _detail(
        _challenge(error={"type": "urn:x", "detail": long_reason}),
        _challenge("dns-01", "pending"),
    )
    result = invoke("orders", "get", "o1")
    assert result.exit_code == 0
    mock_client.orders.get.assert_called_once_with("o1")
    assert f"www.example.com (http-01): {long_reason}" in result.output
    assert "dns-01" in result.output
    assert "(dns-01):" not in result.output


@pytest.mark.parametrize(
    ("error", "shown"),
    [({"type": "urn:x"}, "urn:x"), ({"code": 5}, "{'code': 5}")],
)
def test_get_shows_an_error_without_detail(invoke, mock_client, error, shown):
    mock_client.orders.get.return_value = _detail(_challenge(error=error))
    assert f"(http-01): {shown}" in invoke("orders", "get", "o1").output


def test_get_keeps_control_characters_out_of_the_terminal(invoke, mock_client):
    # The text may come from the web server that was being validated.
    mock_client.orders.get.return_value = _detail(
        _challenge(error={"detail": "a\x1b[2Jb\nc"})
    )
    output = invoke("orders", "get", "o1").output
    assert "\x1b" not in output
    assert "a\\x1b[2Jb\\nc" in output


@pytest.mark.parametrize("name", ["example.com", "*.example.com"])
def test_get_marks_wildcards(invoke, mock_client, name):
    mock_client.orders.get.return_value = _detail(
        _challenge("dns-01", "valid"), name=name, wildcard=True
    )
    output = invoke("orders", "get", "o1").output
    assert "*.example.com" in output
    assert "*.*." not in output
    assert "Validation errors" not in output


def test_get_json_is_the_server_answer(invoke, mock_client):
    detail = _detail(_challenge())
    mock_client.orders.get.return_value = detail
    result = invoke("--format", "json", "orders", "get", "o1")
    assert json.loads(result.output) == detail

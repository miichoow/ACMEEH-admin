"""CLI: accounts authorizations."""

from __future__ import annotations

import json

AUTHZ = {
    "id": "z1",
    "identifier": {"type": "dns", "value": "example.com"},
    "status": "valid",
    "wildcard": True,
    "expires": None,
    "created_at": "2026-12-30T00:00:00+00:00",
}


def test_one_page(invoke, named):
    named.accounts.list_authorizations.return_value = [AUTHZ]
    result = invoke(
        "accounts", "authorizations", "web", "--status", "valid", "--limit", "5"
    )
    assert result.exit_code == 0
    assert "*.example.com" in result.output
    named.accounts.list_authorizations.assert_called_once_with(
        "account-id", status="valid", limit=5
    )


def test_every_page_as_json(invoke, named):
    named.accounts.list_all_authorizations.return_value = [AUTHZ]
    result = invoke("--format", "json", "accounts", "authorizations", "web", "--all")
    assert json.loads(result.stdout) == [AUTHZ]
    named.accounts.list_all_authorizations.assert_called_once_with("account-id")


def test_offset_with_all_is_refused(invoke, named):
    result = invoke("accounts", "authorizations", "web", "--all", "--offset", "1")
    assert result.exit_code == 2
    assert "--offset cannot be combined" in result.output
    named.resolve.account.assert_not_called()

"""CLI: accounts check-identifier."""

from __future__ import annotations

import json

NAME = {"type": "dns", "value": "www.example.com"}
ALLOWED = {"identifier": NAME, "allowed": True, "problems": []}
REFUSED = {
    "identifier": NAME,
    "allowed": False,
    "problems": [
        {"rule": "account", "type": "t", "detail": "The account is revoked"},
        {"rule": "allowlist", "type": "t", "detail": "Not\nauthorized"},
    ],
}


def test_allowed(invoke, named):
    named.accounts.check_identifier.return_value = ALLOWED
    result = invoke("accounts", "check-identifier", "web", "www.example.com")
    assert result.exit_code == 0
    assert result.output == "www.example.com: allowed\n"
    named.accounts.check_identifier.assert_called_once_with(
        "account-id", "www.example.com"
    )


def test_refused(invoke, named):
    named.accounts.check_identifier.return_value = REFUSED
    result = invoke("accounts", "check-identifier", "web", "x", "--type", "dns")
    assert result.exit_code == 1
    assert result.output.splitlines() == [
        "www.example.com: refused",
        "  account: The account is revoked",
        "  allowlist: Not\\nauthorized",
    ]
    named.accounts.check_identifier.assert_called_once_with(
        "account-id", "x", type="dns"
    )


def test_json(invoke, named):
    named.accounts.check_identifier.return_value = REFUSED
    result = invoke("--format", "json", "accounts", "check-identifier", "web", "x")
    assert result.exit_code == 1
    assert json.loads(result.stdout) == REFUSED

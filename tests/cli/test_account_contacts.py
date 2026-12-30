"""CLI: accounts set-contacts."""

from __future__ import annotations

import pytest

OPS, PKI = "mailto:ops@example.com", "mailto:pki@example.com"


def test_replace(invoke, named):
    named.accounts.set_contacts.return_value = {"id": "a1", "contacts": [OPS, PKI]}
    result = invoke("accounts", "set-contacts", "web", OPS, PKI, "-d", "INC-1")
    assert result.exit_code == 0
    assert PKI in result.output
    named.accounts.set_contacts.assert_called_once_with(
        "account-id", [OPS, PKI], description="INC-1"
    )


def test_clear(invoke, named):
    named.accounts.set_contacts.return_value = {"id": "a1", "contacts": []}
    assert invoke("accounts", "set-contacts", "web", "--clear").exit_code == 0
    named.accounts.set_contacts.assert_called_once_with("account-id", [])


@pytest.mark.parametrize("args", [[], [OPS, "--clear"]])
def test_contacts_or_clear(invoke, named, args):
    result = invoke("accounts", "set-contacts", "web", *args)
    assert result.exit_code == 2
    assert "--clear" in result.output
    named.accounts.set_contacts.assert_not_called()

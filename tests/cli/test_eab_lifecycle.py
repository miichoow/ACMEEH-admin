"""CLI: EAB limit, HMAC rotation, account revocation and descriptions."""

from __future__ import annotations

import json

import pytest

USAGE = {
    "id": "e",
    "kid": "web",
    "max_accounts": 3,
    "effective_max_accounts": 3,
    "accounts_registered": 2,
    "remaining_accounts": 1,
    "active_accounts": 1,
}


@pytest.mark.parametrize(
    ("args", "target", "positional"),
    [
        (("eab", "create", "k"), "eab.create", ("k", "")),
        (("eab", "revoke", "e"), "eab.revoke", ("e",)),
        (("eab", "rotate-hmac", "e"), "eab.rotate_hmac", ("e",)),
        (("eab", "set-label", "e", "x"), "eab.set_label", ("e", "x")),
        (("eab", "add-identifier", "e", "i"), "eab.add_identifier", ("e", "i")),
        (("eab", "remove-identifier", "e", "i"), "eab.remove_identifier", ("e", "i")),
        (
            ("identifiers", "create", "dns", "a.lu"),
            "identifiers.create",
            ("dns", "a.lu"),
        ),
        (("identifiers", "delete", "i", "--yes"), "identifiers.delete", ("i",)),
        (
            ("identifiers", "add-account", "i", "a"),
            "identifiers.add_account",
            ("i", "a"),
        ),
        (
            ("identifiers", "remove-account", "i", "a"),
            "identifiers.remove_account",
            ("i", "a"),
        ),
        (("accounts", "revoke", "a", "--yes"), "accounts.revoke", ("a",)),
    ],
)
def test_description_is_passed_on(invoke, mock_client, args, target, positional):
    group, name = target.split(".")
    method = getattr(getattr(mock_client, group), name)
    method.return_value = dict(USAGE)
    assert invoke(*args).exit_code == 0
    method.assert_called_once_with(*positional)
    method.reset_mock()
    assert invoke(*args, "-d", "INC-1").exit_code == 0
    method.assert_called_once_with(*positional, description="INC-1")


@pytest.mark.parametrize(
    ("text", "value"), [("3", 3), ("unlimited", "unlimited"), ("default", None)]
)
def test_set_policy_values(invoke, mock_client, text, value):
    mock_client.eab.set_max_accounts.return_value = dict(USAGE)
    assert invoke("eab", "set-policy", "e", "--max-accounts", text).exit_code == 0
    mock_client.eab.set_max_accounts.assert_called_once_with("e", value)


@pytest.mark.parametrize("text", ["0", "-1", "abc", "1.5"])
def test_invalid_limit_is_a_usage_error(invoke, mock_client, text):
    assert invoke("eab", "set-policy", "e", "--max-accounts", text).exit_code == 2
    mock_client.eab.set_max_accounts.assert_not_called()


def test_create_with_limit_refuses_default(invoke, mock_client):
    mock_client.eab.create.return_value = dict(USAGE)
    assert invoke("eab", "create", "k", "--max-accounts", "3").exit_code == 0
    mock_client.eab.create.assert_called_once_with("k", "", max_accounts=3)
    assert invoke("eab", "create", "k", "--max-accounts", "default").exit_code == 2


@pytest.mark.parametrize(
    ("change", "expected", "absent"),
    [
        (
            {
                "effective_max_accounts": 1,
                "active_accounts": 5,
                "remaining_accounts": 0,
            },
            "5 active accounts for a limit of 1",
            "rotate-hmac",
        ),
        ({}, "rotate-hmac", "active accounts for"),
        (
            {"effective_max_accounts": None, "remaining_accounts": None},
            "rotate-hmac",
            "limit of",
        ),
        ({"accounts_registered": 0, "active_accounts": 0}, None, "Warning"),
    ],
)
def test_set_policy_warnings(invoke, mock_client, change, expected, absent):
    mock_client.eab.set_max_accounts.return_value = {**USAGE, **change}
    result = invoke("eab", "set-policy", "e", "--max-accounts", "3")
    if expected:
        assert expected in result.stderr
    assert absent not in result.stderr


def test_json_output_stays_clean(invoke, mock_client):
    mock_client.eab.rotate_hmac.return_value = {**USAGE, "hmac_key": "new-key"}
    result = invoke("--format", "json", "eab", "rotate-hmac", "e")
    assert json.loads(result.stdout)["hmac_key"] == "new-key"
    assert "accounts list --eab-kid web" in result.stderr


def test_list_shows_limit_and_accounts(invoke, mock_client):
    older_server = {"id": "o", "kid": "old"}
    unlimited = {**USAGE, "id": "u", "effective_max_accounts": None}
    mock_client.eab.list.return_value = [dict(USAGE), unlimited, older_server]
    table = invoke("eab", "list").stdout
    assert "1/2" in table
    assert "unlimited" in table
    data = json.loads(invoke("--format", "json", "eab", "list").stdout)
    assert data[0] == USAGE


def test_account_revocation_is_confirmed(invoke, mock_client):
    mock_client.accounts.revoke.return_value = {"id": "a", "status": "revoked"}
    assert invoke("accounts", "revoke", "a", input="n\n").exit_code == 1
    mock_client.accounts.revoke.assert_not_called()
    assert (
        invoke("accounts", "revoke", "a", "--reason", "retired", input="y\n").exit_code
        == 0
    )
    mock_client.accounts.revoke.assert_called_once_with("a", reason="retired")


def test_audit_table_shows_the_description(invoke, mock_client):
    entry = {
        "id": "1",
        "action": "revoke_eab",
        "details": {"description": "INC-1\nsecond"},
    }
    mock_client.audit.list_page.return_value = (
        [entry, {"id": "2", "details": None}],
        None,
    )
    table = invoke("audit", "list").stdout
    assert "DESCRIPTION" in table
    assert "INC-1\\nsecond" in table
    data = json.loads(invoke("--format", "json", "audit", "list").stdout)
    assert "description" not in data[0]

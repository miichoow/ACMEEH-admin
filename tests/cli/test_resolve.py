"""Commands accept names and send the matching IDs."""

from __future__ import annotations

import pytest

from acmeeh_admin import AcmeehLookupError


@pytest.mark.parametrize(
    ("command", "target", "ids"),
    [
        ("eab get web", "eab.get", ["eab-id"]),
        ("eab revoke web", "eab.revoke", ["eab-id"]),
        ("eab rotate-hmac web", "eab.rotate_hmac", ["eab-id"]),
        (
            "eab set-policy web --max-accounts 2",
            "eab.set_max_accounts",
            ["eab-id", 2],
        ),
        (
            "eab add-identifier web a.lu",
            "eab.add_identifier",
            ["eab-id", "identifier-id"],
        ),
        (
            "eab remove-identifier web a.lu",
            "eab.remove_identifier",
            ["eab-id", "identifier-id"],
        ),
        ("eab list-identifiers web", "eab.list_identifiers", ["eab-id"]),
        (
            "eab assign-profile web srv",
            "eab.assign_csr_profile",
            ["eab-id", "profile-id"],
        ),
        (
            "eab unassign-profile web",
            "eab.unassign_csr_profile",
            ["eab-id", "linked-id"],
        ),
        ("eab get-profile web", "eab.get_csr_profile", ["eab-id"]),
        ("identifiers get a.lu", "identifiers.get", ["identifier-id"]),
        ("identifiers delete a.lu --yes", "identifiers.delete", ["identifier-id"]),
        (
            "identifiers add-account a.lu web",
            "identifiers.add_account",
            ["identifier-id", "account-id"],
        ),
        (
            "identifiers remove-account a.lu web",
            "identifiers.remove_account",
            ["identifier-id", "account-id"],
        ),
        (
            "identifiers list-for-account web",
            "identifiers.list_for_account",
            ["account-id"],
        ),
        ("profiles get srv", "profiles.get", ["profile-id"]),
        (
            "profiles update srv new {} --description d",
            "profiles.update",
            ["profile-id", "new", {}, "d"],
        ),
        ("profiles delete srv --yes", "profiles.delete", ["profile-id"]),
        ("profiles validate srv Q1NS", "profiles.validate", ["profile-id", "Q1NS"]),
        (
            "profiles assign-account srv web",
            "profiles.assign_account",
            ["profile-id", "account-id"],
        ),
        (
            "profiles unassign-account srv web",
            "profiles.unassign_account",
            ["profile-id", "account-id"],
        ),
        (
            "profiles get-for-account web",
            "profiles.get_for_account",
            ["account-id"],
        ),
        ("users get dupont", "users.get", ["user-id"]),
        ("users delete dupont --yes", "users.delete", ["user-id"]),
        ("accounts get web", "accounts.get", ["account-id"]),
        ("accounts revoke web --yes", "accounts.revoke", ["account-id"]),
    ],
)
def test_names_become_ids(invoke, named, command, target, ids):
    group, name = target.split(".")
    result = invoke("--format", "json", *command.split())
    getattr(getattr(named, group), name).assert_called_once_with(*ids)
    assert "Error" not in result.output


def test_users_update(invoke, named):
    invoke("--format", "json", "users", "update", "dupont", "--disabled")
    named.resolve.user.assert_called_once_with("dupont")
    named.users.update.assert_called_once_with("user-id", enabled=False)


def test_nothing_is_changed_when_a_name_is_ambiguous(invoke, named):
    named.resolve.account.side_effect = AcmeehLookupError("Several ACME accounts")
    result = invoke("accounts", "revoke", "web", "--yes")
    assert result.exit_code == 1
    assert "Error: Several ACME accounts" in result.output
    named.accounts.revoke.assert_not_called()

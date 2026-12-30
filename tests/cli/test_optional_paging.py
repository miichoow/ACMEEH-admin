"""CLI: --limit, --offset, --all and filters of the listings."""

from __future__ import annotations

import pytest

# command, method for one answer, method for every page, arguments
LISTINGS = [
    ("eab list", "eab.list", "eab.list_all", ()),
    (
        "eab list-identifiers web",
        "eab.list_identifiers",
        "eab.list_all_identifiers",
        ("eab-id",),
    ),
    ("identifiers list", "identifiers.list", "identifiers.list_all", ()),
    (
        "identifiers list-for-account web",
        "identifiers.list_for_account",
        "identifiers.list_all_for_account",
        ("account-id",),
    ),
    ("users list", "users.list", "users.list_all", ()),
    ("profiles list", "profiles.list", "profiles.list_all", ()),
    ("lockouts list", "lockouts.list", "lockouts.list_all", ()),
]
FILTERS = [
    (
        "identifiers list --type dns --value example.com",
        "identifiers.list",
        {"type": "dns", "value": "example.com"},
    ),
    (
        "eab list --kid web --label prod --not-revoked",
        "eab.list",
        {"kid": "web", "label": "prod", "revoked": False},
    ),
    ("eab list --revoked", "eab.list", {"revoked": True}),
]


def find(client, name):
    resource, method = name.split(".")
    return getattr(getattr(client, resource), method)


@pytest.mark.parametrize(("command", "one", "every", "args"), LISTINGS)
def test_pages(invoke, named, command, one, every, args):
    find(named, one).return_value = []
    find(named, every).return_value = []
    words = command.split()

    assert invoke(*words).exit_code == 0
    find(named, one).assert_called_with(*args)
    assert invoke(*words, "--limit", "5", "--offset", "10").exit_code == 0
    find(named, one).assert_called_with(*args, limit=5, offset=10)
    find(named, every).assert_not_called()

    assert invoke(*words, "--all", "--limit", "5").exit_code == 0
    find(named, every).assert_called_once_with(*args, limit=5)


@pytest.mark.parametrize("command", [row[0] for row in LISTINGS])
def test_offset_with_all_is_refused(invoke, named, command):
    result = invoke(*command.split(), "--all", "--offset", "1")
    assert result.exit_code == 2
    assert "--offset cannot be combined" in result.output


@pytest.mark.parametrize(("command", "method", "filters"), FILTERS)
def test_filters(invoke, named, command, method, filters):
    find(named, method).return_value = []
    assert invoke(*command.split()).exit_code == 0
    find(named, method).assert_called_once_with(**filters)

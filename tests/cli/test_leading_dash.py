"""A thumbprint may start with a hyphen, which the command line reads as an option."""

from __future__ import annotations

import pytest

HINT = "put -- before it"
COMMANDS = [
    ("accounts", "get"),
    ("accounts", "revoke", "--yes"),
    ("identifiers", "add-account", "a.lu"),
    ("identifiers", "remove-account", "a.lu"),
    ("identifiers", "list-for-account"),
    ("profiles", "assign-account", "srv"),
    ("profiles", "unassign-account", "srv"),
    ("profiles", "get-for-account"),
]


@pytest.mark.parametrize("command", COMMANDS)
@pytest.mark.parametrize("start", ["-A", "-d", "--"])
def test_error_tells_how_to_pass_the_thumbprint(invoke, named, command, start):
    thumbprint = start.ljust(43, "x")
    result = invoke(*command, thumbprint)
    assert result.exit_code == 2
    assert "\nIf a thumbprint starts with '-', put -- before it." in result.output
    named.resolve.account.assert_not_called()


@pytest.mark.parametrize("command", COMMANDS)
def test_thumbprint_after_a_double_hyphen(invoke, named, command):
    thumbprint = "-".ljust(43, "x")
    invoke("--format", "json", *command, "--", thumbprint)
    named.resolve.account.assert_called_once_with(thumbprint)


def test_other_usage_errors_have_no_hint(invoke):
    result = invoke("accounts", "get", "--bogus")
    assert result.exit_code == 2
    assert HINT not in " ".join(result.output.split())

"""Nothing is confirmed before the object is known to exist."""

from __future__ import annotations

import pytest

from acmeeh_admin import AcmeehLookupError

COMMANDS = [
    ("accounts", "revoke", "account"),
    ("identifiers", "delete", "identifier"),
    ("profiles", "delete", "profile"),
    ("users", "delete", "user"),
]


@pytest.mark.parametrize(("group", "action", "kind"), COMMANDS)
def test_no_prompt_when_the_name_is_not_resolved(invoke, named, group, action, kind):
    getattr(named.resolve, kind).side_effect = AcmeehLookupError("Several match")
    result = invoke(group, action, "x", input="y\n")
    assert result.exit_code == 1
    assert "Error: Several match" in result.output
    assert "[y/N]" not in result.output
    getattr(getattr(named, group), action).assert_not_called()


@pytest.mark.parametrize(("group", "action", "kind"), COMMANDS)
@pytest.mark.parametrize("answer", ["n\n", ""])
def test_nothing_is_done_without_a_yes(invoke, named, group, action, kind, answer):
    result = invoke(group, action, "x", input=answer)
    assert result.exit_code == 1
    assert "[y/N]" in result.output
    getattr(getattr(named, group), action).assert_not_called()


@pytest.mark.parametrize(("group", "action", "kind"), COMMANDS)
def test_action_runs_after_a_yes(invoke, named, group, action, kind):
    result = invoke("--format", "json", group, action, "x", input="y\n")
    assert "[y/N]" in result.output
    getattr(getattr(named, group), action).assert_called_once_with(f"{kind}-id")

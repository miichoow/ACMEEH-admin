"""The CLI survives error bodies that are not RFC 7807 objects."""

from __future__ import annotations

import responses

from acmeeh_admin.cli.main import cli


def test_cli_does_not_crash_on_non_object_error(runner, mocked_responses):
    mocked_responses.add(
        responses.GET,
        "https://acme.test/api/me",
        body="[]",
        status=502,
        content_type="application/json",
    )
    result = runner.invoke(
        cli, ["--server", "https://acme.test", "--token", "t", "users", "me"]
    )
    assert result.exit_code == 1
    assert "Error [502]" in result.output

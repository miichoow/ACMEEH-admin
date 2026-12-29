"""Confirmation prompts must not end up in the output that a script reads."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from acmeeh_admin.cli.main import cli

ACCOUNT = "11111111-1111-1111-1111-111111111111"


@pytest.mark.parametrize(
    "args",
    [
        ["ca", "test-sign"],
        ["accounts", "revoke", ACCOUNT],
        ["certificates", "bulk-revoke", '{"domain": "a.example"}'],
    ],
)
def test_json_output_holds_only_json(args):
    client = MagicMock()
    client.resolve.account.return_value = ACCOUNT
    client.ca.test_sign.return_value = {"ok": True}
    client.accounts.revoke.return_value = {"ok": True}
    client.certificates.bulk_revoke.side_effect = lambda *a, dry_run, **k: (
        {"matching_certificates": 1, "certificates": []} if dry_run else {"ok": True}
    )
    with patch("acmeeh_admin.cli._helpers.AcmeehAdminClient", return_value=client):
        result = CliRunner().invoke(
            cli,
            [
                "--server",
                "https://acme.test",
                "--token",
                "t",
                "--format",
                "json",
                *args,
            ],
            input="y\n",
        )
    assert result.exit_code == 0, result.output
    # CliRunner itself echoes the answer that a terminal would show.
    assert json.loads(result.stdout.removeprefix(" y\n")) == {"ok": True}
    assert "[y/N]" in result.stderr

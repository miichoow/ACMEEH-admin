"""Names are sent as typed: click must not expand them on Windows."""

from __future__ import annotations

from unittest.mock import patch

import click
import pytest

from acmeeh_admin.cli.main import cli


@pytest.mark.parametrize(
    ("group", "kind", "name"),
    [
        ("identifiers", "identifier", "*.example.com"),
        ("eab", "eab", "team[ab]"),
        ("eab", "eab", "~"),
        ("eab", "eab", "%ACMEEH_TEST%"),
        ("eab", "eab", "$ACMEEH_TEST"),
    ],
)
def test_name_is_not_expanded(mock_client, monkeypatch, tmp_path, group, kind, name):
    # CliRunner passes the arguments itself and so skips the expansion.
    (tmp_path / "www.example.com").touch()
    (tmp_path / "teama").touch()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ACMEEH_TEST", "expanded")
    monkeypatch.setattr(
        "sys.argv",
        ["acmeeh-admin", "--server", "https://test.local", group, "get", name],
    )
    getattr(mock_client, group).get.return_value = {}
    with (
        patch("acmeeh_admin.cli._helpers.AcmeehAdminClient", return_value=mock_client),
        pytest.raises(SystemExit) as exit_info,
    ):
        cli()
    assert exit_info.value.code == 0
    getattr(mock_client.resolve, kind).assert_called_once_with(name)


def test_expansion_is_off_on_every_platform():
    # The test above can only fail on Windows; this one fails anywhere.
    with patch.object(click.Group, "main") as main:
        cli()
    assert main.call_args.kwargs["windows_expand_args"] is False

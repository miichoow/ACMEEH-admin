"""A failing audit export must raise the library errors, not raw exceptions."""

from __future__ import annotations

from unittest.mock import patch

import pytest
import requests
import responses
from click.testing import CliRunner

from acmeeh_admin import AcmeehAdminError, AcmeehConnectionError
from acmeeh_admin.cli.main import cli

URL = "https://acme.test/api/audit-log/export"
CLI = ["--server", "https://acme.test", "--token", "t", "audit", "export"]


def _interrupted(*args, **kwargs):
    raise requests.exceptions.ChunkedEncodingError("Connection broken")


def test_html_page(client, mocked_responses):
    mocked_responses.add(
        responses.POST, URL, body="<html>login</html>", content_type="text/html"
    )
    with pytest.raises(AcmeehAdminError, match="not valid NDJSON"):
        client.audit.export()


def test_connection_dropped(client, mocked_responses):
    mocked_responses.add(responses.POST, URL, body='{"id": "1"}\n')
    with (
        patch.object(requests.Response, "iter_lines", _interrupted),
        pytest.raises(AcmeehConnectionError, match="interrupted"),
    ):
        client.audit.export()


def test_cli_reports_dropped_connection(mocked_responses):
    mocked_responses.add(responses.POST, URL, body='{"id": "1"}\n')
    with patch.object(requests.Response, "iter_lines", _interrupted):
        result = CliRunner().invoke(cli, CLI, catch_exceptions=False)
    assert result.exit_code == 1
    assert "interrupted" in result.stderr


def test_cli_reports_unwritable_output_file(mocked_responses, tmp_path):
    mocked_responses.add(responses.POST, URL, body='{"id": "1"}\n')
    target = tmp_path / "missing" / "audit.json"
    result = CliRunner().invoke(
        cli, [*CLI, "-o", str(target)], catch_exceptions=False
    )
    assert result.exit_code == 1
    assert "Cannot write" in result.stderr

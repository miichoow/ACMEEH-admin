"""Text that the output encoding does not support never aborts a command."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest
from click.testing import CliRunner

from acmeeh_admin.cli.main import cli

LABEL = "\u65e5\u672c"


@pytest.mark.parametrize("charset", ["cp1252", "latin-1"])
def test_unencodable_characters_are_escaped(listed_label, charset):
    result = CliRunner(charset=charset).invoke(
        cli, ["--server", "https://test.local", "--token", "t", "eab", "list"]
    )
    assert result.exception is None
    assert "\\u65e5\\u672c" in result.output


def test_utf8_output_is_unchanged(listed_label):
    result = CliRunner().invoke(
        cli, ["--server", "https://test.local", "--token", "t", "eab", "list"]
    )
    assert LABEL in result.output


@pytest.mark.parametrize(
    ("encoding", "expected"),
    [("cp1252", b"\\u65e5"), ("cp1252:replace", b"??"), ("utf-8", LABEL.encode())],
)
def test_real_redirected_stdout(encoding, expected):
    code = (
        "from acmeeh_admin.cli.output import escape_unencodable_output, output\n"
        "escape_unencodable_output()\n"
        "output([{'label': '\\u65e5\\u672c'}])\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        check=False,
        env={**os.environ, "PYTHONIOENCODING": encoding},
    )
    assert proc.returncode == 0, proc.stderr
    assert expected in proc.stdout


@pytest.fixture
def listed_label(mock_client, monkeypatch):
    mock_client.eab.list.return_value = [{"id": "1", "kid": "k", "label": LABEL}]
    monkeypatch.setattr(
        "acmeeh_admin.cli._helpers.AcmeehAdminClient", lambda *a, **k: mock_client
    )

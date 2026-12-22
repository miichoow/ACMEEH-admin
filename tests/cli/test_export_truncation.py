"""`audit export` tells the operator when the server cut the export."""

from __future__ import annotations

import json
import warnings

import pytest

from acmeeh_admin.cli.main import cli
from acmeeh_admin.exceptions import AcmeehExportTruncatedWarning

ENTRY = {
    "id": "1",
    "action": "login",
    "user_id": None,
    "created_at": "t",
    "details": {},
}


def _truncated(**_kwargs):
    warnings.warn("cut at 10000 entries", AcmeehExportTruncatedWarning, stacklevel=1)
    return [ENTRY]


def test_warning_goes_to_stderr_and_stdout_stays_clean(runner, mock_client):
    from unittest.mock import patch

    mock_client.audit.export.side_effect = _truncated
    with patch("acmeeh_admin.cli._helpers.AcmeehAdminClient", return_value=mock_client):
        result = runner.invoke(
            cli,
            [
                "--server",
                "https://t",
                "--token",
                "x",
                "--format",
                "json",
                "audit",
                "export",
            ],
        )
    assert result.exit_code == 0
    assert [json.loads(line) for line in result.stdout.splitlines()] == [ENTRY]
    assert "Warning: cut at 10000 entries" in result.stderr


def test_warning_is_shown_when_writing_to_a_file(invoke, mock_client, tmp_path):
    mock_client.audit.export.side_effect = _truncated
    out = tmp_path / "audit.ndjson"
    result = invoke("audit", "export", "-o", str(out))
    assert result.exit_code == 0
    assert "Exported 1 entries" in result.output
    assert "Warning: cut at 10000 entries" in result.output
    assert json.loads(out.read_text().strip()) == ENTRY


def test_no_warning_when_the_export_is_complete(invoke, mock_client):
    mock_client.audit.export.return_value = [ENTRY]
    result = invoke("audit", "export")
    assert "Warning" not in result.output


def test_other_warnings_are_not_swallowed(invoke, mock_client):
    def export(**_kwargs):
        warnings.warn("something else", DeprecationWarning, stacklevel=1)
        return [ENTRY]

    mock_client.audit.export.side_effect = export
    with pytest.warns(DeprecationWarning, match="something else"):
        result = invoke("audit", "export")
    assert result.exit_code == 0
    assert "something else" not in result.stderr

"""CLI: certificates revoke."""

from __future__ import annotations

import json

import pytest

CERT = {"serial_number": "0a1b", "san_values": ["www.example.com"], "revoked_at": None}


@pytest.fixture(autouse=True)
def _cert(mock_client):
    mock_client.certificates.get_by_serial.return_value = CERT
    mock_client.certificates.revoke.return_value = {**CERT, "revoked_at": "2026-12-30"}


def test_revoke(invoke, mock_client):
    result = invoke(
        "certificates", "revoke", "0a1b", "--reason", "4", "-d", "INC-1", "--yes"
    )
    assert result.exit_code == 0
    assert "2026-12-30" in result.output
    mock_client.certificates.revoke.assert_called_once_with(
        "0a1b", reason=4, description="INC-1"
    )


@pytest.mark.parametrize(("answer", "code", "calls"), [("y\n", 0, 1), ("n\n", 1, 0)])
def test_the_question_names_the_certificate(invoke, mock_client, answer, code, calls):
    result = invoke("--format", "json", "certificates", "revoke", "0a1b", input=answer)
    assert result.exit_code == code
    assert "www.example.com" in result.stderr
    assert mock_client.certificates.revoke.call_count == calls
    if calls:
        # The runner of click before 8.5 echoes the answer to stdout, before the JSON.
        shown = json.loads(result.stdout[result.stdout.index("{") :])
        assert shown["revoked_at"] == "2026-12-30"


def test_certificate_without_names(invoke, mock_client):
    mock_client.certificates.get_by_serial.return_value = {
        "serial_number": "0a1b",
        "san_values": None,
    }
    result = invoke("certificates", "revoke", "0a1b", input="y\n")
    assert result.exit_code == 0
    assert "no name" in result.stderr

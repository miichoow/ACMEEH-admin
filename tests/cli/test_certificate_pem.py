"""CLI: certificates pem."""

from __future__ import annotations

import pytest

CHAIN = "-----BEGIN CERTIFICATE-----\nAAAA\n-----END CERTIFICATE-----\n"


@pytest.mark.parametrize("fmt", ["table", "json"])
@pytest.mark.parametrize("chain", [CHAIN, CHAIN.rstrip("\n")])
def test_stdout_holds_the_chain_only(invoke, mock_client, fmt, chain):
    mock_client.certificates.get_pem.return_value = chain
    result = invoke("--format", fmt, "certificates", "pem", "0abc")
    assert result.exit_code == 0
    assert result.output == CHAIN
    mock_client.certificates.get_pem.assert_called_once_with("0abc")


def test_output_file(invoke, mock_client, tmp_path):
    mock_client.certificates.get_pem.return_value = CHAIN
    target = tmp_path / "chain.pem"
    result = invoke("certificates", "pem", "0abc", "-o", str(target))
    assert result.exit_code == 0
    assert "Certificate chain written to" in result.output
    assert target.read_bytes() == CHAIN.encode()


def test_unwritable_file(invoke, mock_client, tmp_path):
    mock_client.certificates.get_pem.return_value = CHAIN
    target = tmp_path / "missing" / "chain.pem"
    result = invoke("certificates", "pem", "0abc", "-o", str(target))
    assert result.exit_code == 1
    assert "Cannot write" in result.output

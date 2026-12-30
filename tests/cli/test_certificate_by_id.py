"""CLI: certificates get-by-id."""

from __future__ import annotations


def test_get_by_id(invoke, mock_client):
    mock_client.certificates.get_by_id.return_value = {"serial_number": "0a1b"}
    result = invoke("certificates", "get-by-id", "c1")
    assert result.exit_code == 0
    assert "0a1b" in result.output
    mock_client.certificates.get_by_id.assert_called_once_with("c1")

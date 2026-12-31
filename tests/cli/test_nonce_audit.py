"""CLI: audit nonces."""

from __future__ import annotations

ENTRY = {
    "nonce": "n" * 80,
    "client_ip": "192.0.2.1",
    "consumed_at": "2026-12-31T09:00:00+00:00",
}


def test_nonces(invoke, mock_client):
    mock_client.audit.nonces.return_value = [ENTRY]
    result = invoke(
        "audit", "nonces", "--client-ip", "192.0.2.1", "--since", "2026-12-01"
    )
    assert result.exit_code == 0
    assert ENTRY["nonce"] in result.output
    mock_client.audit.nonces.assert_called_once_with(
        client_ip="192.0.2.1", since="2026-12-01"
    )


def test_all_nonces(invoke, mock_client):
    mock_client.audit.nonces_all.return_value = [ENTRY]
    result = invoke("audit", "nonces", "--nonce", "n", "--limit", "9", "--all")
    assert result.exit_code == 0
    mock_client.audit.nonces_all.assert_called_once_with(nonce="n", limit=9)

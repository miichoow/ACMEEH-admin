"""CLI: ca reset-circuit-breaker."""

from __future__ import annotations


def test_reset(invoke, mock_client):
    mock_client.ca.reset_circuit_breaker.return_value = {
        "previous_state": "open",
        "state": "closed",
    }
    result = invoke("ca", "reset-circuit-breaker", "-d", "CA is back")
    assert result.exit_code == 0
    assert "open" in result.output
    mock_client.ca.reset_circuit_breaker.assert_called_once_with(
        description="CA is back"
    )

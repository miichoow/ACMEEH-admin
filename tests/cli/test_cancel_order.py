"""CLI: orders cancel."""

from __future__ import annotations

import json

import pytest

ORDER = {
    "id": "o1",
    "status": "invalid",
    "identifiers": [{"type": "dns", "value": "www.example.com"}],
}


@pytest.fixture(autouse=True)
def _order(mock_client):
    mock_client.orders.cancel.return_value = ORDER


def test_cancel(invoke, mock_client):
    result = invoke("orders", "cancel", "o1", "--yes", "-d", "INC-1")
    assert result.exit_code == 0
    assert "www.example.com" in result.output
    mock_client.orders.cancel.assert_called_once_with("o1", description="INC-1")


def test_json(invoke):
    result = invoke("--format", "json", "orders", "cancel", "o1", "--yes")
    assert json.loads(result.stdout) == ORDER


@pytest.mark.parametrize(("answer", "code", "calls"), [("y\n", 0, 1), ("n\n", 1, 0)])
def test_confirmation(invoke, mock_client, answer, code, calls):
    assert invoke("orders", "cancel", "o1", input=answer).exit_code == code
    assert mock_client.orders.cancel.call_count == calls

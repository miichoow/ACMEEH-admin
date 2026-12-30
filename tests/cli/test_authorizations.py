"""CLI: authorizations deactivate."""

from __future__ import annotations

import json

import pytest

AUTHZ = {
    "id": "z1",
    "identifier": {"type": "dns", "value": "example.com"},
    "status": "deactivated",
    "wildcard": True,
    "expires": None,
    "challenges": [{"type": "dns-01"}],
}


@pytest.fixture(autouse=True)
def _authz(mock_client):
    mock_client.authorizations.deactivate.return_value = AUTHZ


def test_deactivate(invoke, mock_client):
    result = invoke("authorizations", "deactivate", "z1", "--yes", "-d", "INC-1")
    assert result.exit_code == 0
    assert "*.example.com" in result.output
    mock_client.authorizations.deactivate.assert_called_once_with(
        "z1", description="INC-1"
    )


def test_json(invoke):
    result = invoke("--format", "json", "authorizations", "deactivate", "z1", "--yes")
    assert json.loads(result.stdout) == AUTHZ


@pytest.mark.parametrize(("answer", "code", "calls"), [("y\n", 0, 1), ("n\n", 1, 0)])
def test_confirmation(invoke, mock_client, answer, code, calls):
    result = invoke("authorizations", "deactivate", "z1", input=answer)
    assert result.exit_code == code
    assert mock_client.authorizations.deactivate.call_count == calls

"""`logout` with no token must not call the server."""

from __future__ import annotations


def test_logout_without_a_token_does_not_call_the_server(invoke, mock_client):
    mock_client.token = None
    result = invoke("logout")
    assert result.exit_code == 0
    assert "Not logged in" in result.output
    mock_client.logout.assert_not_called()

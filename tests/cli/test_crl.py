"""Tests for CLI CRL commands."""

from __future__ import annotations


class TestRebuild:
    def test_rebuild(self, invoke, mock_client):
        mock_client.crl.rebuild.return_value = {"status": "rebuilding"}
        result = invoke("crl", "rebuild")
        assert result.exit_code == 0


def test_status_does_not_rebuild(invoke, mock_client):
    mock_client.crl.get_status.return_value = {"stale": False, "revoked_count": 3}
    result = invoke("crl", "status")
    assert result.exit_code == 0
    assert "revoked_count  3" in result.output
    mock_client.crl.rebuild.assert_not_called()

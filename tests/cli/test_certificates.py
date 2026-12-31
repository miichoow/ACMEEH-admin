"""Tests for CLI certificates commands."""

from __future__ import annotations

import json
from typing import ClassVar

import pytest

CERT = {
    "serial_number": "ABC123",
    "san_values": ["example.com"],
    "not_after": "2026-01-01T00:00:00Z",
    "revoked_at": None,
}


class TestSearch:
    def test_search_default(self, invoke, mock_client):
        mock_client.certificates.search.return_value = [CERT]
        result = invoke("certificates", "search")
        assert result.exit_code == 0
        assert "ABC123" in result.output

    def test_search_with_filters(self, invoke, mock_client):
        mock_client.certificates.search.return_value = []
        result = invoke(
            "certificates",
            "search",
            "--domain",
            "example.com",
            "--status",
            "active",
            "--account-id",
            "acc-1",
            "--serial",
            "XYZ",
            "--expiring-before",
            "2026-06-01",
            "--limit",
            "5",
            "--offset",
            "0",
        )
        assert result.exit_code == 0
        mock_client.certificates.search.assert_called_once_with(
            domain="example.com",
            status="active",
            account_id="acc-1",
            serial="XYZ",
            fingerprint=None,
            expiring_before="2026-06-01",
            limit=5,
            offset=0,
        )


class TestGetCertificate:
    def test_get_by_serial(self, invoke, mock_client):
        mock_client.certificates.get_by_serial.return_value = CERT
        result = invoke("certificates", "get", "ABC123")
        assert result.exit_code == 0

    def test_get_by_fingerprint(self, invoke, mock_client):
        mock_client.certificates.get_by_fingerprint.return_value = CERT
        result = invoke("certificates", "get-by-fingerprint", "aabbccdd")
        assert result.exit_code == 0
        mock_client.certificates.get_by_fingerprint.assert_called_once_with("aabbccdd")


class TestBulkRevoke:
    PREVIEW: ClassVar[dict] = {
        "dry_run": True,
        "matching_certificates": 3,
        "serial_numbers": ["A", "B", "C"],
    }

    @pytest.mark.parametrize("fmt", ["table", "json"])
    def test_bulk_revoke_with_failures_exits_1(self, invoke, mock_client, fmt):
        errors = [{"serial_number": str(n), "error": "CA error"} for n in range(50)]
        mock_client.certificates.bulk_revoke.side_effect = [
            {**self.PREVIEW, "matching_certificates": 70},
            {"revoked": 10, "errors": errors, "total_matched": 70},
        ]
        result = invoke(
            "--format", fmt, "certificates", "bulk-revoke", '{"domain":"a"}', "--yes"
        )
        assert result.exit_code == 1
        assert "60 certificate(s) could not be revoked" in result.stderr
        assert "CA error" in result.stdout

    def test_bulk_revoke_without_failures_exits_0(self, invoke, mock_client):
        mock_client.certificates.bulk_revoke.side_effect = [
            {**self.PREVIEW, "matching_certificates": 2},
            {"revoked": 2, "errors": [], "total_matched": 2},
        ]
        result = invoke("certificates", "bulk-revoke", '{"domain":"a"}', "--yes")
        assert result.exit_code == 0
        assert result.stderr == ""

    @staticmethod
    def _answer(revoked, remaining, failed=0):
        return {
            "revoked": revoked,
            "errors": [{"serial_number": "a", "error": "CA error"}] * failed,
            "total_matched": revoked + remaining + failed,
            "remaining": remaining,
        }

    def test_bulk_revoke_goes_on_until_nothing_remains(self, invoke, mock_client):
        revoke = mock_client.certificates.bulk_revoke
        revoke.side_effect = [
            {**self.PREVIEW, "matching_certificates": 2500},
            self._answer(1000, 1500),
            self._answer(1000, 500),
            self._answer(500, 0),
        ]
        result = invoke(
            "--format", "json", "certificates", "bulk-revoke", '{"eab_kid":"a"}', "-y"
        )
        assert result.exit_code == 0
        assert json.loads(result.stdout) == self._answer(2500, 0)
        assert "1000 of 2500" in result.stderr
        counts = [c.kwargs["confirm_count"] for c in revoke.call_args_list[1:]]
        assert counts == [2500, 1500, 500]

    @pytest.mark.parametrize("last", [_answer(10, 480, failed=10), _answer(0, 500)])
    def test_bulk_revoke_stops_on_failures(self, invoke, mock_client, last):
        """The same certificates would fail again and again."""
        mock_client.certificates.bulk_revoke.side_effect = [
            {**self.PREVIEW, "matching_certificates": 1500},
            self._answer(1000, 500),
            last,
        ]
        result = invoke("certificates", "bulk-revoke", '{"eab_kid":"a"}', "--yes")
        assert result.exit_code == 1
        assert f"{last['remaining']} certificate(s) are left" in result.stderr
        failed = "10 certificate(s) could not be revoked" in result.stderr
        assert failed is bool(last["errors"])

    def test_dry_run_only_previews(self, invoke, mock_client):
        mock_client.certificates.bulk_revoke.return_value = self.PREVIEW
        filt = json.dumps({"domain": "test.com"})
        result = invoke(
            "certificates", "bulk-revoke", filt, "--reason", "4", "--dry-run"
        )
        assert result.exit_code == 0
        mock_client.certificates.bulk_revoke.assert_called_once_with(
            {"domain": "test.com"},
            reason=4,
            dry_run=True,
        )

    def test_revokes_after_confirmation_with_the_previewed_count(
        self, invoke, mock_client
    ):
        mock_client.certificates.bulk_revoke.side_effect = [
            self.PREVIEW,
            {"revoked": 3},
        ]
        filt = json.dumps({"domain": "example.com"})
        result = invoke("certificates", "bulk-revoke", filt, input="y\n")
        assert result.exit_code == 0
        assert "Revoke 3 certificate(s)?" in result.output
        calls = mock_client.certificates.bulk_revoke.call_args_list
        assert calls[0].kwargs["dry_run"] is True
        assert calls[1].kwargs == {"reason": None, "dry_run": False, "confirm_count": 3}

    def test_declining_the_confirmation_revokes_nothing(self, invoke, mock_client):
        mock_client.certificates.bulk_revoke.return_value = self.PREVIEW
        filt = json.dumps({"domain": "example.com"})
        result = invoke("certificates", "bulk-revoke", filt, input="n\n")
        assert result.exit_code != 0
        mock_client.certificates.bulk_revoke.assert_called_once()

    def test_yes_skips_the_prompt(self, invoke, mock_client):
        mock_client.certificates.bulk_revoke.side_effect = [
            self.PREVIEW,
            {"revoked": 3},
        ]
        filt = json.dumps({"domain": "example.com"})
        result = invoke("certificates", "bulk-revoke", filt, "--yes")
        assert result.exit_code == 0
        assert mock_client.certificates.bulk_revoke.call_count == 2

    def test_nothing_matching_is_not_revoked(self, invoke, mock_client):
        mock_client.certificates.bulk_revoke.return_value = {
            "dry_run": True,
            "matching_certificates": 0,
            "serial_numbers": [],
        }
        result = invoke(
            "certificates", "bulk-revoke", json.dumps({"domain": "x.test"}), "--yes"
        )
        assert result.exit_code == 0
        mock_client.certificates.bulk_revoke.assert_called_once()

    def test_empty_filter_is_refused(self, invoke, mock_client):
        result = invoke("certificates", "bulk-revoke", "{}", "--yes")
        assert result.exit_code != 0
        assert "non-empty JSON object" in result.output
        mock_client.certificates.bulk_revoke.assert_not_called()

    @pytest.mark.parametrize("filt", ["[]", '"all"', "42", "null"])
    def test_non_object_filter_is_refused(self, invoke, mock_client, filt):
        result = invoke("certificates", "bulk-revoke", filt, "--yes")
        assert result.exit_code != 0
        assert "must be a JSON object" in result.output
        mock_client.certificates.bulk_revoke.assert_not_called()

    def test_invalid_json_is_refused(self, invoke, mock_client):
        result = invoke("certificates", "bulk-revoke", "{not json", "--yes")
        assert result.exit_code != 0
        assert "invalid JSON" in result.output
        mock_client.certificates.bulk_revoke.assert_not_called()

"""Tests for CLI audit commands."""

from __future__ import annotations

ENTRY = {
    "id": "550e8400-e29b-41d4-a716-446655440010",
    "action": "create_user",
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "created_at": "2025-01-01T00:00:00Z",
    "details": {},
}


class TestListAudit:
    def test_list(self, invoke, mock_client):
        mock_client.audit.list_page.return_value = ([ENTRY], None)
        result = invoke("audit", "list")
        assert result.exit_code == 0
        assert "create_user" in result.output

    def test_list_with_filters(self, invoke, mock_client):
        mock_client.audit.list_page.return_value = ([ENTRY], None)
        result = invoke(
            "audit",
            "list",
            "--action",
            "create_user",
            "--user-id",
            "uid-1",
            "--since",
            "2025-01-01",
            "--until",
            "2025-12-31",
            "--limit",
            "10",
            "--cursor",
            "abc",
        )
        assert result.exit_code == 0
        mock_client.audit.list_page.assert_called_once_with(
            limit=10,
            cursor="abc",
            action="create_user",
            user_id="uid-1",
            since="2025-01-01",
            until="2025-12-31",
        )

    def test_json_output(self, invoke, mock_client):
        mock_client.audit.list_page.return_value = ([ENTRY], None)
        result = invoke("--format", "json", "audit", "list")
        assert result.exit_code == 0
        assert '"action"' in result.output


class TestExport:
    def test_export_stdout(self, invoke, mock_client):
        mock_client.audit.export.return_value = [ENTRY, ENTRY]
        result = invoke("audit", "export")
        assert result.exit_code == 0

    def test_export_to_file(self, invoke, mock_client, tmp_path):
        mock_client.audit.export.return_value = [ENTRY]
        outfile = str(tmp_path / "audit.ndjson")
        result = invoke("audit", "export", "--output-file", outfile)
        assert result.exit_code == 0
        assert "Exported 1 entries" in result.output

    def test_export_with_filters(self, invoke, mock_client):
        mock_client.audit.export.return_value = []
        result = invoke(
            "audit",
            "export",
            "--action",
            "login",
            "--user-id",
            "uid-1",
            "--since",
            "2025-01-01",
            "--until",
            "2025-12-31",
        )
        assert result.exit_code == 0
        mock_client.audit.export.assert_called_once_with(
            action="login",
            user_id="uid-1",
            since="2025-01-01",
            until="2025-12-31",
        )


class TestNextCursor:
    def test_next_cursor_is_reported_on_stderr(self, invoke, mock_client):
        mock_client.audit.list_page.return_value = ([ENTRY], "CUR123")
        result = invoke("audit", "list", "--limit", "1")
        assert result.exit_code == 0
        assert "--cursor CUR123" in result.output
        assert "repeat the same filters" in result.output

    def test_json_stdout_stays_valid_json(self, runner, mock_client):
        import json
        from unittest.mock import patch

        from acmeeh_admin.cli.main import cli

        mock_client.audit.list_page.return_value = ([ENTRY], "CUR123")
        with patch(
            "acmeeh_admin.cli._helpers.AcmeehAdminClient", return_value=mock_client
        ):
            result = runner.invoke(
                cli,
                ["--server", "https://t", "--token", "x", "--format", "json"]
                + ["audit", "list"],
            )
        assert json.loads(result.stdout) == [ENTRY]
        assert "CUR123" in result.stderr

    def test_no_hint_on_last_page(self, invoke, mock_client):
        mock_client.audit.list_page.return_value = ([ENTRY], None)
        result = invoke("audit", "list")
        assert "--cursor" not in result.output

    def test_all_does_not_use_cursor(self, invoke, mock_client):
        mock_client.audit.list_all.return_value = [ENTRY]
        result = invoke("audit", "list", "--all")
        assert result.exit_code == 0
        mock_client.audit.list_page.assert_not_called()

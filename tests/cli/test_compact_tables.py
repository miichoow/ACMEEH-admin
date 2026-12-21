"""Wide listings show a compact set of columns in table mode only."""

from __future__ import annotations


def test_notifications_table_is_compact(invoke, mock_client):
    mock_client.notifications.list.return_value = [
        {
            "id": "n1",
            "notification_type": "delivery_succeeded",
            "recipient": "a@b.c",
            "status": "pending",
            "created_at": "2026-01-01",
            "subject": "SUBJECT-NOT-SHOWN",
            "error_detail": None,
        }
    ]
    result = invoke("notifications", "list")
    assert "RECIPIENT" in result.output
    assert "SUBJECT" not in result.output
    assert "ERROR_DETAIL" not in result.output


def test_notifications_json_keeps_every_field(invoke, mock_client):
    mock_client.notifications.list.return_value = [{"id": "n1", "subject": "S"}]
    assert '"subject"' in invoke("--format", "json", "notifications", "list").output


def test_list_for_account_table_is_compact(invoke, mock_client):
    mock_client.identifiers.list_for_account.return_value = [
        {
            "id": "i1",
            "identifier_type": "dns",
            "identifier_value": "a.example.com",
            "created_at": "2026-01-01",
            "created_by": "CREATED-BY-NOT-SHOWN",
        }
    ]
    result = invoke("identifiers", "list-for-account", "acct")
    assert "IDENTIFIER_VALUE" in result.output
    assert "CREATED_BY" not in result.output

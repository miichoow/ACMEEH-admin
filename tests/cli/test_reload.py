"""CLI: system reload."""

from __future__ import annotations

from acmeeh_admin import AcmeehAdminError


def test_reload(invoke, mock_client):
    mock_client.system.reload.return_value = {
        "applied": ["logging.level=DEBUG", "notifications"],
        "restart_required": [],
    }
    result = invoke("system", "reload", "-d", "INC-1")
    assert result.exit_code == 0
    assert [line.split(maxsplit=1) for line in result.output.splitlines()] == [
        ["applied", "logging.level=DEBUG, notifications"],
        ["restart_required"],
    ]
    mock_client.system.reload.assert_called_once_with(description="INC-1")


def test_invalid_file(invoke, mock_client):
    mock_client.system.reload.side_effect = AcmeehAdminError(409, "not valid")
    result = invoke("system", "reload")
    assert result.exit_code == 1
    assert "not valid" in result.output

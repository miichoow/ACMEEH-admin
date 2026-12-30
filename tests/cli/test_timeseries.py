"""CLI: system timeseries."""

from __future__ import annotations

import json

DAY = {"date": "2026-12-30", "orders_created": 17, "certificates_issued": 16}
DATA = {"since": "2026-12-30", "until": "2026-12-30", "days": [DAY]}


def test_table_has_one_row_per_day(invoke, mock_client):
    mock_client.system.get_timeseries.return_value = DATA
    result = invoke("system", "timeseries", "--since", "2026-12-30")
    assert result.exit_code == 0
    assert result.output.splitlines()[-1].split() == ["2026-12-30", "17", "16"]
    mock_client.system.get_timeseries.assert_called_once_with(since="2026-12-30")


def test_json(invoke, mock_client):
    mock_client.system.get_timeseries.return_value = DATA
    result = invoke("--format", "json", "system", "timeseries")
    assert json.loads(result.stdout) == DATA

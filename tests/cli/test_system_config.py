"""CLI: system config."""

from __future__ import annotations

import json

import pytest

DATA = {
    "hostname": "acme-1",
    "pid": 42,
    "settings": {
        "dns": {"resolvers": ["10.0.0.1", "10.0.0.2"]},
        "hooks": {"registered": [{"class_path": "a.Hook", "events": []}]},
        "ca": {"profiles": {}},
    },
    "hidden": ["database.password"],
}


@pytest.fixture(autouse=True)
def _config(mock_client):
    mock_client.system.get_config.return_value = DATA


def test_table_has_one_setting_per_line(invoke):
    result = invoke("system", "config")
    assert result.exit_code == 0
    lines = [line.split(maxsplit=1) for line in result.output.splitlines()]
    assert lines == [
        ["hostname", "acme-1"],
        ["pid", "42"],
        ["dns.resolvers", "10.0.0.1, 10.0.0.2"],
        ["hooks.registered.0.class_path", "a.Hook"],
        ["hooks.registered.0.events"],
        ["ca.profiles"],
        ["database.password", "(hidden)"],
    ]


def test_json(invoke):
    assert json.loads(invoke("--format", "json", "system", "config").stdout) == DATA

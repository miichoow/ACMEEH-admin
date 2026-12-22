"""A corrupt config file gives a clean error, not a traceback."""

from __future__ import annotations

import pytest

from acmeeh_admin.cli import config
from acmeeh_admin.cli.main import cli


@pytest.mark.parametrize("content", ['{"token": ', "[]", "\x00\xff"])
def test_corrupt_config_is_a_clean_error(runner, content):
    config.CONFIG_PATH.write_bytes(content.encode("latin-1"))
    result = runner.invoke(cli, ["users", "me"])
    assert result.exit_code == 1
    assert "config file" in result.output
    assert "Traceback" not in result.output
    assert result.exception is None or isinstance(result.exception, SystemExit)

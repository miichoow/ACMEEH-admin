"""Tests for CLI certificate authority commands."""

from __future__ import annotations

import pytest

from acmeeh_admin import AcmeehAdminError


@pytest.mark.parametrize(
    ("args", "answer"), [((), "y\n"), (("--yes",), None)], ids=["prompt", "yes"]
)
def test_test_sign(invoke, mock_client, args, answer):
    mock_client.ca.test_sign.return_value = {"serial_number": "0abc"}
    result = invoke("ca", "test-sign", *args, input=answer)
    assert result.exit_code == 0
    assert "0abc" in result.output
    assert ("[y/N]" in result.output) is (answer is not None)


@pytest.mark.parametrize("answer", ["n\n", ""])
def test_nothing_is_signed_without_a_yes(invoke, mock_client, answer):
    assert invoke("ca", "test-sign", input=answer).exit_code == 1
    mock_client.ca.test_sign.assert_not_called()


def test_a_ca_failure_exits_with_1(invoke, mock_client):
    mock_client.ca.test_sign.side_effect = AcmeehAdminError(502, "token not found")
    result = invoke("ca", "test-sign", "--yes")
    assert result.exit_code == 1
    assert "Error [502]: token not found" in result.output

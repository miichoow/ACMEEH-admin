"""CLI: certificates request-renewal."""

from __future__ import annotations

import pytest

FILTER = '{"account_id": "web"}'
PREVIEW = {"dry_run": True, "matching_certificates": 2, "serial_numbers": ["a", "b"]}


@pytest.fixture(autouse=True)
def _answers(named):
    named.certificates.request_renewal.side_effect = lambda *args, dry_run=False, **kw: (
        PREVIEW if dry_run else {"requested": 2}
    )


@pytest.mark.parametrize(("args", "answer"), [((), "y\n"), (("--yes",), None)])
def test_request(invoke, named, args, answer):
    result = invoke(
        "certificates", "request-renewal", FILTER, "-d", "New CA", *args, input=answer
    )
    assert result.exit_code == 0
    assert "requested" in result.output
    assert ("renewal of 2 certificate(s)?" in result.output) is (answer is not None)
    named.certificates.request_renewal.assert_called_with(
        {"account_id": "account-id"}, confirm_count=2, description="New CA"
    )


@pytest.mark.parametrize(("args", "answer"), [(("--dry-run",), None), ((), "n\n")])
def test_nothing_is_requested(invoke, named, args, answer):
    invoke("certificates", "request-renewal", FILTER, *args, input=answer)
    named.certificates.request_renewal.assert_called_once_with(
        {"account_id": "account-id"}, dry_run=True
    )


def test_an_empty_filter_is_refused(invoke, named):
    assert invoke("certificates", "request-renewal", "{}").exit_code == 2
    named.certificates.request_renewal.assert_not_called()

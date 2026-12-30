"""CLI: certificates search by public key, EAB kid and issue date."""

from __future__ import annotations

import pytest

OPTIONS = {
    "--public-key-fingerprint": ("public_key_fingerprint", "ab" * 32),
    "--eab-kid": ("eab_kid", "web-01"),
    "--issued-before": ("issued_before", "2027-01-01"),
    "--issued-after": ("issued_after", "2026-12-01"),
}


@pytest.mark.parametrize("option", OPTIONS)
@pytest.mark.parametrize("fetch_all", [False, True])
def test_filter(invoke, mock_client, option, fetch_all):
    name, value = OPTIONS[option]
    method = mock_client.certificates.search
    if fetch_all:
        method = mock_client.certificates.search_all
    method.return_value = [{"serial_number": "0a1b"}]
    extra = ["--all"] if fetch_all else []
    result = invoke("certificates", "search", option, value, *extra)
    assert result.exit_code == 0
    assert "0a1b" in result.output
    sent = {k: v for k, v in method.call_args.kwargs.items() if v is not None}
    assert sent == {name: value}

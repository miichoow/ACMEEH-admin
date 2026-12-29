"""Requests during which the server itself waits for the CA or the mail server."""

from __future__ import annotations

from unittest.mock import patch

import pytest
import requests

from acmeeh_admin import AcmeehAdminClient, AcmeehConnectionError

SLOW = [
    lambda c: c.ca.test_sign(),
    lambda c: c.notifications.retry(),
    lambda c: c.notifications.retry_one("n1"),
]


def _timeout_used(call, timeout):
    client = AcmeehAdminClient("https://acme.test", token="t", timeout=timeout)
    with (
        patch.object(
            client._http._session, "request", side_effect=requests.ReadTimeout
        ) as send,
        pytest.raises(AcmeehConnectionError) as exc,
    ):
        call(client)
    return send.call_args.kwargs["timeout"], exc.value.detail


@pytest.mark.parametrize("call", SLOW)
def test_the_client_outlasts_the_30_seconds_the_server_waits(call):
    # An unreachable server is still reported after the usual time.
    timeout, detail = _timeout_used(call, 30)
    assert timeout == (30, 120)
    assert "120s" in detail


@pytest.mark.parametrize("call", SLOW)
def test_a_longer_timeout_is_kept(call):
    assert _timeout_used(call, 300)[0] == (300, 300)


def test_other_requests_use_the_timeout_of_the_client():
    timeout, detail = _timeout_used(lambda c: c.crl.rebuild(), 30)
    assert timeout == 30
    assert "30s" in detail


@pytest.mark.parametrize("timeout", [None, (5, 60)])
@pytest.mark.parametrize("call", [*SLOW, lambda c: c.users.me()])
def test_the_other_timeouts_of_requests_are_passed_on(call, timeout):
    assert _timeout_used(call, timeout)[0] == timeout

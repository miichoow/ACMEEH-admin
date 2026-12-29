"""Tests for the certificate authority resource."""

from __future__ import annotations

import pytest
import responses
from responses import matchers

from acmeeh_admin import AcmeehAdminError
from tests.conftest import ADMIN_PREFIX

URL = f"{ADMIN_PREFIX}/ca/test-sign"


def test_test_sign_confirms(client, mocked_responses):
    mocked_responses.add(
        responses.POST,
        URL,
        json={"serial_number": "0abc"},
        match=[matchers.json_params_matcher({"confirm": True})],
    )
    assert client.ca.test_sign() == {"serial_number": "0abc"}


def test_a_ca_failure_is_raised(client, mocked_responses):
    mocked_responses.add(
        responses.POST,
        URL,
        json={"detail": "CA test signing failed: token not found"},
        status=502,
        content_type="application/problem+json",
    )
    with pytest.raises(AcmeehAdminError, match="token not found"):
        client.ca.test_sign()

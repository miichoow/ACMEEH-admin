"""Download of a certificate chain."""

from __future__ import annotations

import pytest
import responses

from acmeeh_admin import AcmeehAdminError
from tests.conftest import ADMIN_PREFIX, TOKEN

URL = f"{ADMIN_PREFIX}/certificates/0abc/pem"
CHAIN = "-----BEGIN CERTIFICATE-----\nAAAA\n-----END CERTIFICATE-----\n"


@pytest.mark.parametrize(
    "content_type",
    [
        "application/pem-certificate-chain",
        "Application/PEM-certificate-chain; charset=utf-8",
    ],
)
def test_get_pem(client, mocked_responses, content_type):
    mocked_responses.add(responses.GET, URL, body=CHAIN, content_type=content_type)
    assert client.certificates.get_pem("0abc") == CHAIN
    headers = mocked_responses.calls[0].request.headers
    assert headers["Accept"].startswith("application/pem-certificate-chain")
    assert headers["Authorization"] == f"Bearer {TOKEN}"


def test_a_web_page_is_not_a_certificate(client, mocked_responses):
    mocked_responses.add(
        responses.GET, URL, body="<html>Sign in</html>", content_type="text/html"
    )
    with pytest.raises(AcmeehAdminError, match="not application/pem"):
        client.certificates.get_pem("0abc")


def test_server_errors_keep_their_detail(client, mocked_responses):
    mocked_responses.add(
        responses.GET,
        URL,
        json={"detail": "Certificate not found"},
        status=404,
        content_type="application/problem+json",
    )
    with pytest.raises(AcmeehAdminError, match="Certificate not found") as exc:
        client.certificates.get_pem("0abc")
    assert exc.value.status_code == 404

"""Export of the certificates."""

from __future__ import annotations

import io

import pytest
import requests
import responses
from responses import matchers

from acmeeh_admin import AcmeehAdminError, AcmeehConnectionError
from tests.conftest import ADMIN_PREFIX

URL = f"{ADMIN_PREFIX}/certificates/export"


@pytest.mark.parametrize(
    ("export_format", "media_type"),
    [("ndjson", "application/x-ndjson"), ("csv", "text/csv; charset=utf-8")],
)
def test_export(client, mocked_responses, export_format, media_type):
    body = b"x" * 200_000
    query = {"format": export_format, "status": "active"}
    mocked_responses.add(
        responses.GET,
        URL,
        body=body,
        content_type=media_type,
        match=[matchers.query_param_matcher(query)],
    )
    file = io.BytesIO()
    client.certificates.export(file, format=export_format, status="active", domain=None)
    assert file.getvalue() == body


def test_an_interrupted_transfer_raises(client, mocked_responses, monkeypatch):
    mocked_responses.add(responses.GET, URL, content_type="application/x-ndjson")

    def cut(self, chunk_size):
        yield b"first"
        raise requests.exceptions.ChunkedEncodingError("cut")

    monkeypatch.setattr(requests.Response, "iter_content", cut)
    file = io.BytesIO()
    with pytest.raises(AcmeehConnectionError, match="interrupted"):
        client.certificates.export(file)
    assert file.getvalue() == b"first"


@pytest.mark.parametrize(
    ("export_format", "media_type", "header"),
    [("ndjson", "application/x-ndjson", b""), ("csv", "text/csv", b"serial\r\n")],
)
@pytest.mark.parametrize("announced", ["2", "3", None, "unknown"])
def test_a_proxy_that_hides_an_interruption(
    client, mocked_responses, export_format, media_type, header, announced
):
    """Two certificates are received, in what looks like a complete response."""
    mocked_responses.add(
        responses.GET,
        URL,
        body=header + b"first\r\nsecond\r\n",
        content_type=media_type,
        headers={"X-Total-Count": announced} if announced else {},
    )
    if announced != "3":
        client.certificates.export(io.BytesIO(), format=export_format)
        return
    with pytest.raises(AcmeehConnectionError, match="2 of the 3 certificates"):
        client.certificates.export(io.BytesIO(), format=export_format)


def test_older_server(client, mocked_responses):
    mocked_responses.add(
        responses.GET, URL, status=404, json={"detail": "Certificate not found"}
    )
    with pytest.raises(AcmeehAdminError, match="newer than 2.5.0"):
        client.certificates.export(io.BytesIO())


def test_a_page_of_a_proxy_is_not_an_export(client, mocked_responses):
    mocked_responses.add(responses.GET, URL, body="<html>", content_type="text/html")
    with pytest.raises(AcmeehAdminError, match="not application/x-ndjson"):
        client.certificates.export(io.BytesIO())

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

"""Extended tests for HTTP layer — timeout and edge cases."""

from __future__ import annotations

import pytest
import requests
import responses

from acmeeh_admin import AcmeehAdminClient
from acmeeh_admin._http import HttpSession
from acmeeh_admin.exceptions import AcmeehAdminError, AcmeehConnectionError

BASE = "https://acme.test"


class TestTimeout:
    def test_timeout_raises_connection_error(self):
        http = HttpSession(BASE, token="tok", verify_ssl=False, api_prefix="")
        with responses.RequestsMock() as rsps:
            rsps.add(
                responses.GET,
                f"{BASE}/slow",
                body=requests.Timeout("timed out"),
            )
            with pytest.raises(AcmeehConnectionError) as exc_info:
                http.get("/slow")
            assert "timed out" in exc_info.value.detail


class TestGetStreamConnectionError:
    def test_stream_connection_error(self):
        http = HttpSession(BASE, token="tok", verify_ssl=False, api_prefix="")
        with responses.RequestsMock() as rsps:
            rsps.add(
                responses.POST,
                f"{BASE}/export",
                body=ConnectionError("refused"),
            )
            with pytest.raises(AcmeehConnectionError):
                http.get_stream("/export")


class TestNonObjectErrorBodies:
    """Regression: a JSON error body that is not an object used to raise AttributeError."""

    @pytest.mark.parametrize("body", ["[]", '"Bad gateway"', "null", "42", "true"])
    def test_non_object_json_body_gives_an_admin_error(self, body, mocked_responses):
        mocked_responses.add(
            responses.GET,
            "https://acme.test/api/me",
            body=body,
            status=502,
            content_type="application/json",
        )
        client = AcmeehAdminClient("https://acme.test", token="t")
        with pytest.raises(AcmeehAdminError) as exc:
            client.users.me()
        assert exc.value.status_code == 502
        assert exc.value.detail == "Bad Gateway"
        assert exc.value.error_type == "about:blank"

    def test_non_string_detail_and_type_are_ignored(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            "https://acme.test/api/me",
            json={"detail": {"x": 1}, "type": ["y"]},
            status=500,
        )
        client = AcmeehAdminClient("https://acme.test", token="t")
        with pytest.raises(AcmeehAdminError) as exc:
            client.users.me()
        assert exc.value.detail == "Internal Server Error"
        assert exc.value.error_type == "about:blank"

    def test_problem_json_is_still_parsed(self, mocked_responses):
        mocked_responses.add(
            responses.GET,
            "https://acme.test/api/me",
            json={"type": "urn:x", "detail": "nope"},
            status=400,
            content_type="application/problem+json",
        )
        client = AcmeehAdminClient("https://acme.test", token="t")
        with pytest.raises(AcmeehAdminError) as exc:
            client.users.me()
        assert (exc.value.detail, exc.value.error_type) == ("nope", "urn:x")


class TestNonJsonSuccess:
    def test_html_200_raises_typed_error(self, client, mocked_responses):
        mocked_responses.add(
            responses.GET,
            "https://acme.test/api/me",
            body="<html>sign in</html>",
            status=200,
            content_type="text/html",
        )
        with pytest.raises(AcmeehAdminError) as exc:
            client.users.me()
        assert exc.value.status_code == 200
        assert "not valid JSON" in exc.value.detail

    def test_empty_204_is_fine(self, client, mocked_responses):
        mocked_responses.add(
            responses.DELETE, "https://acme.test/api/users/abc", status=204
        )
        client.users.delete("abc")

    def test_json_null_is_fine(self, client, mocked_responses):
        mocked_responses.add(
            responses.GET,
            "https://acme.test/api/accounts/a/csr-profile",
            body="null",
            content_type="application/json",
        )
        assert client.profiles.get_for_account("a") is None

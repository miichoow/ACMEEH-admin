"""Low-level HTTP session wrapper for the ACMEEH Admin API."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote, urlsplit

import requests

from acmeeh_admin.exceptions import (
    AcmeehAdminError,
    AcmeehAuthenticationError,
    AcmeehConnectionError,
    AcmeehInvalidArgumentError,
)

# Read timeout of the requests during which the server waits for its CA or its mail
# server.  Its own limit is 30 seconds by default: a client that gives up at the
# same time never sees the reason of the failure.
SLOW_REQUEST_TIMEOUT = 120


def quote_segment(value: Any) -> str:
    """Return *value* as a single, percent-encoded URL path segment.

    An identifier, serial or fingerprint must never be able to change which
    endpoint is called: ``/``, ``?``, ``#`` and ``%`` are encoded, and the
    ``.`` and ``..`` segments (which HTTP clients resolve before sending) are
    refused, as is an empty value.
    """
    text = str(value)
    if text in ("", ".", ".."):
        raise AcmeehInvalidArgumentError(
            f"Invalid value for a URL path segment: {text!r}"
        )
    return quote(text, safe="")


def _url_credentials_auth(
    request: requests.PreparedRequest,
) -> requests.PreparedRequest:
    """Authentication hook of the session.

    Its presence stops ``requests`` from reading ``~/.netrc``, which would
    replace the bearer token with the netrc login and send that password to the
    server.  Credentials written in the base URL still apply when there is no
    token.
    """
    if "Authorization" not in request.headers:
        username, password = requests.utils.get_auth_from_url(request.url or "")
        if username or password:
            return requests.auth.HTTPBasicAuth(username, password)(request)
    return request


class _Session(requests.Session):
    """``requests.Session`` that never takes credentials from netrc.

    It also refuses the redirects that would change the method of a request.
    """

    def rebuild_method(
        self,
        prepared_request: requests.PreparedRequest,
        response: requests.Response,
    ) -> None:
        """Refuse a redirect that would turn a write into a ``GET``.

        ``requests`` follows a 301, 302 or 303 answer to a ``POST`` (and a 302
        or 303 answer to any other method) with a ``GET``: the operation would
        not be carried out, yet its answer would look like a success.
        """
        method = prepared_request.method
        super().rebuild_method(prepared_request, response)
        if prepared_request.method != method:
            target = urlsplit(str(prepared_request.url))
            raise AcmeehAdminError(
                status_code=response.status_code,
                detail=(
                    f"The server redirected this {method} request to "
                    f"{target.scheme}://{target.netloc.rpartition('@')[2]}{target.path}; "
                    "it was not followed because the request would become a "
                    f"{prepared_request.method}. Use the final address as the server URL"
                ),
                response=response,
            )

    def rebuild_auth(
        self,
        prepared_request: requests.PreparedRequest,
        response: requests.Response,
    ) -> None:
        """On a redirect, drop the token if the host changes, and add nothing."""
        if "Authorization" in prepared_request.headers and self.should_strip_auth(
            str(response.request.url), str(prepared_request.url)
        ):
            del prepared_request.headers["Authorization"]


class HttpSession:
    """Thin wrapper around ``requests.Session``.

    Handles base URL joining, bearer token injection, SSL verification,
    timeout defaults, and RFC 7807 error parsing.
    """

    def __init__(
        self,
        base_url: str,
        token: str | None = None,
        verify_ssl: bool = True,
        timeout: int = 30,
        api_prefix: str = "/api",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        prefix = api_prefix.strip("/")
        self.api_prefix = f"/{prefix}" if prefix else ""
        self.token = token
        self.verify = verify_ssl
        self.timeout = timeout
        self._session = _Session()
        self._session.auth = _url_credentials_auth
        if not verify_ssl:
            import urllib3

            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    def _url(self, path: str) -> str:
        return f"{self.base_url}{self.api_prefix}{path}"

    def _headers(self) -> dict[str, str]:
        headers: dict[str, str] = {"Accept": "application/json"}
        if self.token:
            if not self.token.isascii():
                raise AcmeehInvalidArgumentError(
                    "The token contains non-ASCII characters and cannot be sent"
                )
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    @staticmethod
    def _raise_for_error(resp: requests.Response) -> None:
        """Parse RFC 7807 problem+json or raise a generic error."""
        if resp.status_code < 400:
            return

        detail = resp.reason or "Unknown error"
        error_type = "about:blank"

        content_type = resp.headers.get("Content-Type", "")
        if "json" in content_type:
            try:
                body = resp.json()
            except (ValueError, requests.RequestException):
                # Not JSON, or a streamed body that could not be read.
                body = None
            # A proxy or firewall may answer with JSON that is not an RFC 7807 object.
            if isinstance(body, dict):
                if isinstance(body.get("detail"), str):
                    detail = body["detail"]
                if isinstance(body.get("type"), str):
                    error_type = body["type"]

        if resp.status_code in (401, 403):
            raise AcmeehAuthenticationError(
                status_code=resp.status_code,
                detail=detail,
                error_type=error_type,
                response=resp,
            )

        raise AcmeehAdminError(
            status_code=resp.status_code,
            detail=detail,
            error_type=error_type,
            response=resp,
        )

    def _send(
        self,
        method: str,
        url: str,
        *,
        json: Any = None,
        params: dict[str, Any] | None = None,
        stream: bool = False,
        expect_body: bool = True,
        media_type: str | None = None,
        slow: bool = False,
    ) -> requests.Response:
        """Send a request to an absolute *url*, mapping transport errors and HTTP errors.

        The answer must be JSON, or *media_type* when it is given.  Set *slow* when
        the server has to wait for another one before it answers.
        """
        timeout: Any = self.timeout
        read_timeout = timeout
        # The other forms that requests accepts (None, a pair) are a deliberate choice.
        if slow and isinstance(timeout, (int, float)):
            read_timeout = max(timeout, SLOW_REQUEST_TIMEOUT)
            timeout = (timeout, read_timeout)
        headers = self._headers()
        if media_type is not None:
            headers["Accept"] = f"{media_type}, application/json"
        try:
            resp = self._session.request(
                method,
                url,
                headers=headers,
                json=json,
                params=params,
                verify=self.verify,
                timeout=timeout,
                stream=stream,
            )
        except requests.Timeout as exc:
            # Checked first: ConnectTimeout is both a Timeout and a ConnectionError.
            connecting = isinstance(exc, requests.ConnectTimeout)
            raise AcmeehConnectionError(
                f"Request timed out after {self.timeout if connecting else read_timeout}s",
            ) from exc
        except (requests.RequestException, ConnectionError, ValueError) as exc:
            # ValueError: a malformed URL that requests does not wrap itself.
            raise AcmeehConnectionError(
                f"Cannot connect to {self.base_url}: {exc}",
            ) from exc

        self._raise_for_error(resp)
        if media_type is not None:
            self._require_media_type(resp, media_type)
        elif not stream:
            self._require_json_body(resp, expect_body)
        return resp

    @staticmethod
    def _require_media_type(resp: requests.Response, media_type: str) -> None:
        """Refuse a successful response of another type, such as the page of a proxy."""
        received = resp.headers.get("Content-Type", "").partition(";")[0].strip()
        if received.lower() != media_type:
            raise AcmeehAdminError(
                status_code=resp.status_code,
                detail=f"The server returned a response that is not {media_type}",
                response=resp,
            )

    @staticmethod
    def _require_json_body(resp: requests.Response, expect_body: bool) -> None:
        """Refuse a successful response whose body is not JSON.

        Only a ``204 No Content`` response, or the answer to a request that
        returns no data (``expect_body=False``), may be empty.

        A proxy or captive portal can answer 200 with an HTML page; callers
        would otherwise fail with a raw ``JSONDecodeError``.
        """
        if not resp.content and (resp.status_code == 204 or not expect_body):
            return
        try:
            resp.json()
        except ValueError as exc:
            raise AcmeehAdminError(
                status_code=resp.status_code,
                detail="The server returned a response that is not valid JSON",
                response=resp,
            ) from exc

    def request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: dict[str, Any] | None = None,
        expect_body: bool = True,
    ) -> requests.Response:
        return self._send(
            method,
            self._url(path),
            json=json,
            params=params,
            expect_body=expect_body,
        )

    def get_url(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> requests.Response:
        """GET an absolute URL (e.g. a ``Link: rel="next"`` target)."""
        return self._send("GET", url, params=params)

    def get(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> requests.Response:
        return self.request("GET", path, params=params)

    def get_text(self, path: str, media_type: str) -> str:
        """GET a document that is not JSON and must be of type *media_type*."""
        return self._send("GET", self._url(path), media_type=media_type).text

    def download(
        self, path: str, media_type: str, *, params: dict[str, Any] | None = None
    ) -> requests.Response:
        """GET a large document of type *media_type*, to read piece by piece."""
        return self._send(
            "GET",
            self._url(path),
            params=params,
            media_type=media_type,
            stream=True,
            slow=True,
        )

    def post(
        self,
        path: str,
        *,
        json: Any = None,
        slow: bool = False,
    ) -> requests.Response:
        return self._send("POST", self._url(path), json=json, slow=slow)

    def put(self, path: str, *, json: Any = None) -> requests.Response:
        return self.request("PUT", path, json=json)

    def patch(self, path: str, *, json: Any = None) -> requests.Response:
        return self.request("PATCH", path, json=json)

    def delete(self, path: str, *, json: Any = None) -> requests.Response:
        return self.request("DELETE", path, json=json, expect_body=False)

    def link(self, path: str, *, json: Any = None) -> requests.Response:
        """PUT that creates an association: the answer carries no data."""
        return self.request("PUT", path, json=json, expect_body=False)

    def get_stream(
        self,
        path: str,
        *,
        json: Any = None,
    ) -> requests.Response:
        """POST request that returns a streaming response (for NDJSON)."""
        return self._send("POST", self._url(path), json=json, stream=True)

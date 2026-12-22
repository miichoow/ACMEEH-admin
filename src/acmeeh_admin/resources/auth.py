"""Authentication resource."""

from __future__ import annotations

from typing import Any

from acmeeh_admin.exceptions import AcmeehAdminError
from acmeeh_admin.resources._base import BaseResource


class AuthResource(BaseResource):
    """Login and logout operations."""

    def login(self, username: str, password: str) -> dict[str, Any]:
        """Authenticate and return the login response (includes token).

        The token is also stored on the underlying HTTP session.
        """
        resp = self._http.post(
            "/auth/login",
            json={"username": username, "password": password},
        )
        data = resp.json()
        token = data.get("token") if isinstance(data, dict) else None
        if not isinstance(token, str) or not token:
            raise AcmeehAdminError(
                status_code=resp.status_code,
                detail="The login response does not contain a token; check the "
                "server URL and the API prefix",
                response=resp,
            )
        self._http.token = token
        return data

    def logout(self) -> dict[str, Any]:
        """Revoke the current bearer token."""
        resp = self._http.post("/auth/logout")
        self._http.token = None
        return resp.json()

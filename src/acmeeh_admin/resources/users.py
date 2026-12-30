"""Users resource."""

from __future__ import annotations

import builtins
from typing import Any

from acmeeh_admin._http import quote_segment
from acmeeh_admin.resources._base import BaseResource


class UsersResource(BaseResource):
    """CRUD operations on admin users."""

    def list(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> builtins.list[dict[str, Any]]:
        """List the admin users: all of them without *limit* and *offset*."""
        return self._list("/users", limit=limit, offset=offset)

    def list_all(self, *, limit: int | None = None) -> builtins.list[dict[str, Any]]:
        """Fetch every page of admin users (``limit`` sets the page size)."""
        return self._list_all("/users", limit=limit)

    def create(
        self,
        username: str,
        email: str,
        role: str = "auditor",
    ) -> dict[str, Any]:
        """Create a new admin user. Response includes generated password."""
        resp = self._http.post(
            "/users",
            json={"username": username, "email": email, "role": role},
        )
        return resp.json()

    def get(self, user_id: str) -> dict[str, Any]:
        """Get a specific admin user by ID."""
        return self._http.get(f"/users/{quote_segment(user_id)}").json()

    def update(self, user_id: str, **kwargs: Any) -> dict[str, Any]:
        """Update an admin user (enabled, role)."""
        return self._http.patch(
            f"/users/{quote_segment(user_id)}",
            json=kwargs,
        ).json()

    def delete(self, user_id: str) -> None:
        """Delete an admin user."""
        self._http.delete(f"/users/{quote_segment(user_id)}")

    def revoke_sessions(self, user_id: str) -> dict[str, Any]:
        """Invalidate every token of a user, who stays enabled and can log in again."""
        return self._http.post(
            f"/users/{quote_segment(user_id)}/revoke-sessions"
        ).json()

    def me(self) -> dict[str, Any]:
        """Get the current user's profile."""
        return self._http.get("/me").json()

    def reset_password(self, user_id: str | None = None) -> dict[str, Any]:
        """Reset the password of a user. Response includes new password.

        Without *user_id*, it is the password of the current user.
        """
        if user_id is None:
            return self._http.post("/me/reset-password").json()
        return self._http.post(f"/users/{quote_segment(user_id)}/reset-password").json()

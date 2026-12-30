"""Admin login lockouts resource."""

from __future__ import annotations

import builtins
from typing import Any

from acmeeh_admin._http import quote_segment
from acmeeh_admin.resources._base import BaseResource


class LockoutsResource(BaseResource):
    """Admin logins blocked after too many failures."""

    def list(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> builtins.list[dict[str, Any]]:
        """List the lockouts in force, with their remaining seconds."""
        return self._list("/login-lockouts", limit=limit, offset=offset)

    def list_all(self, *, limit: int | None = None) -> builtins.list[dict[str, Any]]:
        """Fetch every page of lockouts (``limit`` sets the page size)."""
        return self._list_all("/login-lockouts", limit=limit)

    def clear(self, key: str) -> None:
        """Lift a lockout. *key* is ``<IP address>:<username>``, as listed."""
        self._http.delete(f"/login-lockouts/{quote_segment(key)}")

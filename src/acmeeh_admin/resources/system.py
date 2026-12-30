"""Statistics and server state resource."""

from __future__ import annotations

from typing import Any

from acmeeh_admin.resources._base import BaseResource


class SystemResource(BaseResource):
    """Statistics and state of the server."""

    def get_stats(self) -> dict[str, Any]:
        """Count the accounts, orders and certificates by state."""
        return self._http.get("/stats").json()

    def get_timeseries(
        self, *, since: str | None = None, until: str | None = None
    ) -> dict[str, Any]:
        """Count the orders and certificates of each day (UTC).

        *since* and *until* are dates (``YYYY-MM-DD``), both included.  The default
        is the last 30 days.
        """
        return self._http.get(
            "/stats/timeseries", params={"since": since, "until": until}
        ).json()

    def get_config(self) -> dict[str, Any]:
        """Get the ``settings`` in use, and the names of the ``hidden`` ones.

        The answer describes the one server process that handled the request.
        """
        return self._http.get("/system/config").json()

    def get_status(self) -> dict[str, Any]:
        """Get the version and the CA, database pool, worker and hook states.

        The answer describes the one server process that handled the request.
        """
        return self._http.get("/system/status").json()

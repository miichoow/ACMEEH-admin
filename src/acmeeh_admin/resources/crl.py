"""CRL resource."""

from __future__ import annotations

from typing import Any

from acmeeh_admin.resources._base import BaseResource


class CrlResource(BaseResource):
    """CRL management."""

    def get_status(self) -> dict[str, Any]:
        """Get the CRL health status without rebuilding it."""
        return self._http.get("/crl").json()

    def rebuild(self) -> dict[str, Any]:
        """Force a CRL rebuild. Returns health status."""
        return self._http.post("/crl/rebuild").json()

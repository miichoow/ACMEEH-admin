"""ACME authorizations resource."""

from __future__ import annotations

from typing import Any

from acmeeh_admin._http import quote_segment
from acmeeh_admin.resources._base import BaseResource, with_description


class AuthorizationsResource(BaseResource):
    """Deactivate ACME authorizations."""

    def deactivate(
        self, authorization_id: str, *, description: str | None = None
    ) -> dict[str, Any]:
        """Deactivate a pending or valid authorization. Its certificates stay valid."""
        return self._http.post(
            f"/authorizations/{quote_segment(authorization_id)}/deactivate",
            json=with_description(None, description),
        ).json()

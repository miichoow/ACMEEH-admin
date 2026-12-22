"""ACME accounts resource."""

from __future__ import annotations

import builtins
from typing import Any

from acmeeh_admin._http import quote_segment
from acmeeh_admin._pagination import PaginatedIterator
from acmeeh_admin.resources._base import BaseResource, with_description


class AccountsResource(BaseResource):
    """Inspect and revoke ACME accounts."""

    @staticmethod
    def _params(
        *,
        status: str | None,
        eab_only: bool | None,
        eab_kid: str | None,
        contact: str | None,
        created_before: str | None,
        created_after: str | None,
        limit: int | None,
        offset: int | None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if status is not None:
            params["status"] = status
        if eab_only is not None:
            params["eab_only"] = "true" if eab_only else "false"
        if eab_kid is not None:
            params["eab_kid"] = eab_kid
        if contact is not None:
            params["contact"] = contact
        if created_before is not None:
            params["created_before"] = created_before
        if created_after is not None:
            params["created_after"] = created_after
        if limit is not None:
            params["limit"] = limit
        if offset is not None:
            params["offset"] = offset
        return params

    def list(
        self,
        *,
        status: str | None = None,
        eab_only: bool | None = None,
        eab_kid: str | None = None,
        contact: str | None = None,
        created_before: str | None = None,
        created_after: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """List ACME accounts with optional filters."""
        params = self._params(
            status=status,
            eab_only=eab_only,
            eab_kid=eab_kid,
            contact=contact,
            created_before=created_before,
            created_after=created_after,
            limit=limit,
            offset=offset,
        )
        return self._http.get("/accounts", params=params).json()

    def list_all(
        self,
        *,
        status: str | None = None,
        eab_only: bool | None = None,
        eab_kid: str | None = None,
        contact: str | None = None,
        created_before: str | None = None,
        created_after: str | None = None,
        limit: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """Fetch every page of accounts (``limit`` sets the page size)."""
        params = self._params(
            status=status,
            eab_only=eab_only,
            eab_kid=eab_kid,
            contact=contact,
            created_before=created_before,
            created_after=created_after,
            limit=limit,
            offset=None,
        )
        return PaginatedIterator(
            self._http, "/accounts", params=params, by_offset=True
        ).collect()

    def get(self, account_id: str) -> dict[str, Any]:
        """Get a single ACME account with contacts, EAB kid, and CSR profile."""
        return self._http.get(f"/accounts/{quote_segment(account_id)}").json()

    def revoke(
        self,
        account_id: str,
        *,
        reason: str | None = None,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Revoke an ACME account. Its certificates stay valid."""
        body = {"reason": reason} if reason is not None else None
        return self._http.post(
            f"/accounts/{quote_segment(account_id)}/revoke",
            json=with_description(body, description),
        ).json()

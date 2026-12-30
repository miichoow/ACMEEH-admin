"""ACME accounts resource."""

from __future__ import annotations

import builtins
from typing import Any

from acmeeh_admin._http import quote_segment
from acmeeh_admin._pagination import PaginatedIterator
from acmeeh_admin.resources._base import BaseResource, with_description


class AccountsResource(BaseResource):
    """Manage ACME accounts."""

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

    def list_authorizations(
        self,
        account_id: str,
        *,
        status: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """List the authorizations of an account, one page at a time."""
        return self._list(
            f"/accounts/{quote_segment(account_id)}/authorizations",
            status=status,
            limit=limit,
            offset=offset,
        )

    def list_all_authorizations(
        self,
        account_id: str,
        *,
        status: str | None = None,
        limit: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """Fetch every page of authorizations (``limit`` sets the page size)."""
        return self._list_all(
            f"/accounts/{quote_segment(account_id)}/authorizations",
            status=status,
            limit=limit,
        )

    def check_identifier(
        self, account_id: str, value: str, *, type: str | None = None
    ) -> dict[str, Any]:
        """Tell whether an account may order a name: ``allowed`` and ``problems``.

        *type* is ``"dns"`` or ``"ip"``; the server works it out by default.
        """
        return self._http.get(
            f"/accounts/{quote_segment(account_id)}/check-identifier",
            params={"value": value, "type": type},
        ).json()

    def set_contacts(
        self,
        account_id: str,
        contacts: builtins.list[str],
        *,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Replace every contact of an account, for example ``mailto:a@b.lu``.

        An empty list removes them.
        """
        return self._http.put(
            f"/accounts/{quote_segment(account_id)}/contacts",
            json=with_description({"contacts": contacts}, description),
        ).json()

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

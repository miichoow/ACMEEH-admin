"""Allowed identifiers resource."""

from __future__ import annotations

import builtins
from typing import Any

from acmeeh_admin._http import quote_segment
from acmeeh_admin.resources._base import BaseResource, with_description


class IdentifiersResource(BaseResource):
    """Allowed identifier management and account associations."""

    def list(
        self,
        *,
        type: str | None = None,
        value: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """List the allowed identifiers: all of them without *limit* and *offset*."""
        return self._list(
            "/allowed-identifiers", type=type, value=value, limit=limit, offset=offset
        )

    def list_all(
        self,
        *,
        type: str | None = None,
        value: str | None = None,
        limit: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """Fetch every page of allowed identifiers (``limit`` sets the page size)."""
        return self._list_all(
            "/allowed-identifiers", type=type, value=value, limit=limit
        )

    def create(
        self,
        identifier_type: str,
        value: str,
        *,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Create a new allowed identifier."""
        body = {"type": identifier_type, "value": value}
        return self._http.post(
            "/allowed-identifiers", json=with_description(body, description)
        ).json()

    def get(self, identifier_id: str) -> dict[str, Any]:
        """Get an allowed identifier with its associated accounts."""
        return self._http.get(
            f"/allowed-identifiers/{quote_segment(identifier_id)}",
        ).json()

    def delete(self, identifier_id: str, *, description: str | None = None) -> None:
        """Delete an allowed identifier."""
        self._http.delete(
            f"/allowed-identifiers/{quote_segment(identifier_id)}",
            json=with_description(None, description),
        )

    def add_account(
        self, identifier_id: str, account_id: str, *, description: str | None = None
    ) -> None:
        """Associate an allowed identifier with an ACME account."""
        self._http.link(
            f"/allowed-identifiers/{quote_segment(identifier_id)}/accounts/{quote_segment(account_id)}",
            json=with_description(None, description),
        )

    def remove_account(
        self, identifier_id: str, account_id: str, *, description: str | None = None
    ) -> None:
        """Remove an identifier-account association."""
        self._http.delete(
            f"/allowed-identifiers/{quote_segment(identifier_id)}/accounts/{quote_segment(account_id)}",
            json=with_description(None, description),
        )

    def list_for_account(
        self,
        account_id: str,
        *,
        limit: int | None = None,
        offset: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """List allowed identifiers for a specific ACME account.

        All of them without *limit* and *offset*.
        """
        return self._list(
            f"/accounts/{quote_segment(account_id)}/allowed-identifiers",
            limit=limit,
            offset=offset,
        )

    def list_all_for_account(
        self, account_id: str, *, limit: int | None = None
    ) -> builtins.list[dict[str, Any]]:
        """Fetch every page of them (``limit`` sets the page size)."""
        return self._list_all(
            f"/accounts/{quote_segment(account_id)}/allowed-identifiers", limit=limit
        )

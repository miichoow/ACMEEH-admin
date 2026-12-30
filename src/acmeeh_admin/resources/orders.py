"""ACME orders resource."""

from __future__ import annotations

import builtins
from typing import Any

from acmeeh_admin._http import quote_segment
from acmeeh_admin._pagination import PaginatedIterator
from acmeeh_admin.resources._base import BaseResource, with_description


class OrdersResource(BaseResource):
    """Inspect and cancel ACME orders."""

    @staticmethod
    def _params(**filters: Any) -> dict[str, Any]:
        return {name: value for name, value in filters.items() if value is not None}

    def list(
        self,
        *,
        status: str | None = None,
        account_id: str | None = None,
        domain: str | None = None,
        created_before: str | None = None,
        created_after: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """List ACME orders, newest first.

        *domain* is an identifier of the order (exact match).
        """
        params = self._params(
            status=status,
            account_id=account_id,
            domain=domain,
            created_before=created_before,
            created_after=created_after,
            limit=limit,
            offset=offset,
        )
        return self._http.get("/orders", params=params).json()

    def list_all(
        self,
        *,
        status: str | None = None,
        account_id: str | None = None,
        domain: str | None = None,
        created_before: str | None = None,
        created_after: str | None = None,
        limit: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """Fetch every page of orders (``limit`` sets the page size)."""
        params = self._params(
            status=status,
            account_id=account_id,
            domain=domain,
            created_before=created_before,
            created_after=created_after,
            limit=limit,
        )
        return PaginatedIterator(
            self._http, "/orders", params=params, by_offset=True
        ).collect()

    def get(self, order_id: str) -> dict[str, Any]:
        """Get an order with its authorizations, challenges and validation errors."""
        return self._http.get(f"/orders/{quote_segment(order_id)}").json()

    def cancel(
        self, order_id: str, *, description: str | None = None
    ) -> dict[str, Any]:
        """Cancel a pending or ready order; its account can still place others."""
        return self._http.post(
            f"/orders/{quote_segment(order_id)}/cancel",
            json=with_description(None, description),
        ).json()

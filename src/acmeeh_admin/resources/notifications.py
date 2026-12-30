"""Notifications resource."""

from __future__ import annotations

import builtins
from typing import Any

from acmeeh_admin._http import quote_segment
from acmeeh_admin._pagination import PaginatedIterator
from acmeeh_admin.resources._base import BaseResource


class NotificationsResource(BaseResource):
    """Notification management."""

    def list(
        self,
        *,
        status: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """List notifications with optional filters."""
        params: dict[str, Any] = {}
        if status is not None:
            params["status"] = status
        if limit is not None:
            params["limit"] = limit
        if offset is not None:
            params["offset"] = offset
        return self._http.get("/notifications", params=params).json()

    def list_all(
        self,
        *,
        status: str | None = None,
        limit: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """Fetch every page of notifications (``limit`` sets the page size)."""
        params: dict[str, Any] = {}
        if status is not None:
            params["status"] = status
        if limit is not None:
            params["limit"] = limit
        return PaginatedIterator(
            self._http, "/notifications", params=params, by_offset=True
        ).collect()

    def retry(self) -> dict[str, Any]:
        """Retry failed notifications. Returns {"retried": count}."""
        return self._http.post("/notifications/retry", slow=True).json()

    def retry_one(self, notification_id: str) -> dict[str, Any]:
        """Send one failed notification again and return it.

        Its ``status`` is ``sent``, or ``failed`` if the mail server refused it again.
        """
        return self._http.post(
            f"/notifications/{quote_segment(notification_id)}/retry", slow=True
        ).json()

    def send_test(self) -> dict[str, Any]:
        """Send a test message to the current user. Returns {"recipient": address}."""
        return self._http.post("/notifications/test", slow=True).json()

    def purge(self, days: int = 30) -> dict[str, Any]:
        """Purge old sent notifications. Returns {"purged": count}."""
        return self._http.post(
            "/notifications/purge",
            json={"days": days},
        ).json()

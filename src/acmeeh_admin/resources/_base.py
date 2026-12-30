"""Base resource class for Admin API sub-clients."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from acmeeh_admin._pagination import PaginatedIterator

if TYPE_CHECKING:
    from acmeeh_admin._http import HttpSession


def with_description(
    body: dict[str, Any] | None, description: str | None
) -> dict[str, Any] | None:
    """Add *description* to a request body; ``None`` when there is nothing to send."""
    if description is None:
        return body
    return {**(body or {}), "description": description}


class BaseResource:
    """Base class providing HTTP access to all resource sub-clients."""

    def __init__(self, http: HttpSession) -> None:
        self._http = http

    def _list(self, path: str, **params: Any) -> list[dict[str, Any]]:
        """Return one answer of a listing; parameters that are ``None`` are not sent."""
        return self._http.get(path, params=params).json()

    def _list_all(self, path: str, **params: Any) -> list[dict[str, Any]]:
        """Return every page of a listing."""
        return PaginatedIterator(
            self._http, path, params=params, by_offset=True
        ).collect()

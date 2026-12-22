"""Pagination helpers for the ACMEEH Admin API client."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

from acmeeh_admin._http import HttpSession

# Matches: <URL>;rel="next"
_LINK_NEXT_RE = re.compile(r'<([^>]+)>;\s*rel="next"')


def parse_link_next(header: str | None) -> str | None:
    """Extract the ``rel="next"`` URL from a Link header.

    Returns ``None`` if no next link is present.
    """
    if not header:
        return None
    match = _LINK_NEXT_RE.search(header)
    return match.group(1) if match else None


def parse_link_next_query(header: str | None) -> str | None:
    """Return only the query string of the ``rel="next"`` URL of a Link header.

    The scheme, host and path of the link are deliberately dropped: the server
    builds them from the request it received, so behind a reverse proxy they can
    name an internal host, and following them would also send the bearer token
    to whatever host the link names.  Returns ``None`` when there is no next
    link or when it carries no query (it could not lead to another page).
    """
    url = parse_link_next(header)
    if url is None:
        return None
    return urlsplit(url).query or None


def parse_link_next_cursor(header: str | None) -> str | None:
    """Return the ``cursor`` value of the ``rel="next"`` URL of a Link header, if any."""
    query = parse_link_next_query(header)
    if query is None:
        return None
    values = parse_qs(query).get("cursor")
    return values[0] if values else None


class PaginatedIterator:
    """Lazily iterate over paginated API responses.

    Follows ``Link: <url>;rel="next"`` headers to fetch subsequent pages.  Only
    the query string of the link is used; the request is always sent to the
    configured base URL.  Yields individual items (dicts) from each page's JSON array.

    With *by_offset*, for a listing that pages by ``offset``, a link that
    carries a cursor is replaced by the next offset: ACMEEH before 2.3 sends
    such links, which lead back to the first page and lose the filters.
    """

    def __init__(
        self,
        http: HttpSession,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        by_offset: bool = False,
    ) -> None:
        self._http = http
        self._url = http._url(path)
        self._params: dict[str, Any] | None = params
        self._query: str | None = None
        self._by_offset = by_offset
        self._offset = int((params or {}).get("offset") or 0)
        self._started = False
        self._done = False

    def __iter__(self) -> PaginatedIterator:
        return self

    def __next__(self) -> list[dict[str, Any]]:
        """Fetch the next page and return its items as a list.

        Raises ``StopIteration`` when no more pages exist.
        """
        if self._done:
            raise StopIteration

        if not self._started:
            resp = self._http.get_url(self._url, params=self._params)
            self._started = True
        else:
            # The query of a Link header already carries the filters and the
            # paging position, so the first request's params are not repeated.
            resp = self._http.get_url(f"{self._url}?{self._query}")

        data = resp.json()
        self._offset += len(data or [])
        next_query = parse_link_next_query(resp.headers.get("Link"))
        if self._by_offset and next_query and "cursor" in parse_qs(next_query):
            given = {k: v for k, v in (self._params or {}).items() if v is not None}
            next_query = urlencode({**given, "offset": self._offset}, doseq=True)
        # A link that repeats the current query would loop forever.
        self._done = next_query is None or next_query == self._query
        self._query = next_query

        if not data:
            self._done = True
            raise StopIteration
        return data

    def collect(self) -> list[dict[str, Any]]:
        """Fetch all pages and return a flat list of all items."""
        items: list[dict[str, Any]] = []
        for page in self:
            items.extend(page)
        return items

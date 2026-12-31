"""Audit log resource."""

from __future__ import annotations

import builtins
import json as _json
import warnings
from typing import Any
from urllib.parse import parse_qsl

import requests

from acmeeh_admin._pagination import parse_link_next_cursor, parse_link_next_query
from acmeeh_admin.exceptions import (
    AcmeehAdminError,
    AcmeehConnectionError,
    AcmeehExportTruncatedWarning,
)
from acmeeh_admin.resources._base import BaseResource

# Matches every entry.  A next link that loses it comes from ACMEEH before 2.3.
_ALWAYS = "1970-01-01T00:00:00+00:00"


class AuditResource(BaseResource):
    """Audit log viewing and export."""

    @staticmethod
    def _list_params(
        *,
        limit: int | None,
        cursor: str | None,
        action: str | None,
        user_id: str | None,
        since: str | None,
        until: str | None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if limit is not None:
            params["limit"] = limit
        if cursor is not None:
            params["cursor"] = cursor
        if action is not None:
            params["action"] = action
        if user_id is not None:
            params["user_id"] = user_id
        if since is not None:
            params["since"] = since
        if until is not None:
            params["until"] = until
        return params

    def list(
        self,
        *,
        limit: int | None = None,
        cursor: str | None = None,
        action: str | None = None,
        user_id: str | None = None,
        since: str | None = None,
        until: str | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """Fetch a single page of audit log entries.

        Use :meth:`list_page` to also get the cursor of the next page.
        """
        return self.list_page(
            limit=limit,
            cursor=cursor,
            action=action,
            user_id=user_id,
            since=since,
            until=until,
        )[0]

    def list_page(
        self,
        *,
        limit: int | None = None,
        cursor: str | None = None,
        action: str | None = None,
        user_id: str | None = None,
        since: str | None = None,
        until: str | None = None,
    ) -> tuple[builtins.list[dict[str, Any]], str | None]:
        """Fetch a single page and the cursor of the next one.

        Returns ``(entries, next_cursor)``; ``next_cursor`` is ``None`` on the
        last page, and can be passed as ``cursor`` to fetch the following page.
        """
        params = self._list_params(
            limit=limit,
            cursor=cursor,
            action=action,
            user_id=user_id,
            since=since,
            until=until,
        )
        resp = self._http.get("/audit-log", params=params)
        return resp.json(), parse_link_next_cursor(resp.headers.get("Link"))

    def list_all(
        self,
        *,
        limit: int | None = None,
        **filters: str,
    ) -> builtins.list[dict[str, Any]]:
        """Fetch all audit log pages and return a flat list.

        ACMEEH before 2.3 applies its cursor to the newest entries only and
        drops the filters from its links.  There, each page is asked for by
        date instead: *until* the oldest entry already read.
        """
        params: dict[str, Any] = {"since": _ALWAYS}
        params.update({k: v for k, v in filters.items() if v is not None})
        if limit is not None:
            params["limit"] = limit
        entries: dict[str, dict[str, Any]] = {}
        while True:
            resp = self._http.get("/audit-log", params=params)
            page = resp.json()
            known = len(entries)
            entries.update((e["id"], e) for e in page or [])
            query = parse_link_next_query(resp.headers.get("Link"))
            if not page or query is None:
                break
            following = dict(parse_qsl(query))
            if "since" in following:
                if len(entries) == known:
                    break  # the server repeats itself
                params = following
                continue
            params["until"] = page[-1]["created_at"]
            if len(entries) == known:
                # The whole page has the same date: only a larger one goes on.
                params["limit"] = 2 * len(page)
        return list(entries.values())

    def nonces(
        self,
        *,
        nonce: str | None = None,
        client_ip: str | None = None,
        since: str | None = None,
        until: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """List one page of the nonces that ACME clients have used, newest first.

        Empty unless the server records them (``nonce.audit_consumed``).
        """
        return self._list(
            "/nonce-audit",
            nonce=nonce,
            client_ip=client_ip,
            since=since,
            until=until,
            limit=limit,
            offset=offset,
        )

    def nonces_all(
        self,
        *,
        nonce: str | None = None,
        client_ip: str | None = None,
        since: str | None = None,
        until: str | None = None,
        limit: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """Fetch every page of :meth:`nonces` (``limit`` sets the page size)."""
        return self._list_all(
            "/nonce-audit",
            nonce=nonce,
            client_ip=client_ip,
            since=since,
            until=until,
            limit=limit,
        )

    def export(
        self,
        *,
        action: str | None = None,
        user_id: str | None = None,
        since: str | None = None,
        until: str | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """Export audit log as parsed NDJSON entries.

        The server caps an export (``max_page_size`` x 10 entries, newest
        first).  When it cuts the export, an
        :class:`~acmeeh_admin.exceptions.AcmeehExportTruncatedWarning` is
        issued: narrow the filters, or use :meth:`list_all`, to get the rest.
        """
        filters: dict[str, str] = {}
        if action is not None:
            filters["action"] = action
        if user_id is not None:
            filters["user_id"] = user_id
        if since is not None:
            filters["since"] = since
        if until is not None:
            filters["until"] = until

        resp = self._http.get_stream(
            "/audit-log/export",
            json=filters or None,
        )
        if resp.headers.get("X-Export-Truncated", "").lower() == "true":
            limit = resp.headers.get("X-Export-Limit")
            warnings.warn(
                "The audit export was cut at "
                + (f"{limit} entries" if limit else "the server's cap")
                + "; the oldest entries are missing. Narrow the filters "
                "(for example with since/until) to get the rest.",
                AcmeehExportTruncatedWarning,
                stacklevel=2,
            )
        entries = []
        try:
            with resp:
                for line in resp.iter_lines(decode_unicode=True):
                    if line:
                        entries.append(_json.loads(line))
        except requests.RequestException as exc:
            raise AcmeehConnectionError(
                f"The audit export was interrupted: {exc}",
            ) from exc
        except ValueError as exc:
            # For example the sign-in page of a proxy.
            raise AcmeehAdminError(
                status_code=resp.status_code,
                detail="The server returned a response that is not valid NDJSON",
                response=resp,
            ) from exc
        return entries

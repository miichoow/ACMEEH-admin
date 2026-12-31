"""Certificates resource."""

from __future__ import annotations

from typing import Any, BinaryIO

import requests

from acmeeh_admin._http import quote_segment
from acmeeh_admin._pagination import PaginatedIterator
from acmeeh_admin.exceptions import AcmeehAdminError, AcmeehConnectionError
from acmeeh_admin.resources._base import BaseResource, with_description


class CertificatesResource(BaseResource):
    """Certificate search, lookup, and bulk operations."""

    def search(self, **filters: Any) -> list[dict[str, Any]]:
        """Search certificates with optional filters.

        Supported filters: account_id, serial, fingerprint, status,
        domain, eab_kid, public_key_fingerprint (SHA-256, hex), expiring_before,
        issued_before, issued_after, limit, offset.
        """
        params = {k: v for k, v in filters.items() if v is not None}
        return self._http.get("/certificates", params=params).json()

    def search_all(self, **filters: Any) -> list[dict[str, Any]]:
        """Search certificates and follow ``Link`` headers to collect every page.

        Accepts the same filters as :meth:`search`; ``limit`` sets the page size.
        """
        params = {k: v for k, v in filters.items() if v is not None}
        return PaginatedIterator(
            self._http, "/certificates", params=params, by_offset=True
        ).collect()

    def export(self, file: BinaryIO, *, format: str = "ndjson", **filters: Any) -> None:
        """Write every matching certificate to a binary *file*, as ``ndjson`` or ``csv``.

        Accepts the filters of :meth:`search`, except ``limit`` and ``offset``.
        The PEM chains are left out.  When the transfer is interrupted, *file* has
        the beginning of the export and ``AcmeehConnectionError`` is raised.  That is
        also the case when fewer certificates arrive than the server announced: some
        proxies hide an interruption.
        """
        params = {k: v for k, v in filters.items() if v is not None}
        media_type = "text/csv" if format == "csv" else "application/x-ndjson"
        try:
            resp = self._http.download(
                "/certificates/export", media_type, params={**params, "format": format}
            )
        except AcmeehAdminError as exc:
            if exc.status_code != 404:
                raise
            # An older server takes "export" for a serial number.
            raise AcmeehAdminError(
                status_code=404,
                detail="This server cannot export certificates; "
                "it needs an ACMEEH newer than 2.5.0",
                response=exc.response,
            ) from exc
        lines = 0
        with resp:
            chunks = resp.iter_content(chunk_size=65536)
            while True:
                try:
                    chunk = next(chunks, None)
                except requests.RequestException as exc:
                    raise AcmeehConnectionError(
                        f"The export was interrupted: {exc}"
                    ) from exc
                if chunk is None:
                    break
                lines += chunk.count(b"\n")
                file.write(chunk)
        received = lines - 1 if format == "csv" else lines
        announced = resp.headers.get("X-Total-Count", "")
        if announced.isdecimal() and received < int(announced):
            raise AcmeehConnectionError(
                f"Only {received} of the {announced} certificates arrived: the export was "
                "interrupted, or some no longer match since it began. Run it again"
            )

    def get_by_serial(self, serial: str) -> dict[str, Any]:
        """Get a certificate by serial number."""
        return self._http.get(f"/certificates/{quote_segment(serial)}").json()

    def get_by_fingerprint(self, fingerprint: str) -> dict[str, Any]:
        """Get a certificate by SHA-256 fingerprint (hex)."""
        return self._http.get(
            f"/certificates/by-fingerprint/{quote_segment(fingerprint)}",
        ).json()

    def get_by_id(self, certificate_id: str) -> dict[str, Any]:
        """Get a certificate by its ID, the ``certificate_id`` of an order."""
        return self._http.get(
            f"/certificates/by-id/{quote_segment(certificate_id)}"
        ).json()

    def revoke(
        self,
        serial: str,
        *,
        reason: int | None = None,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Revoke one certificate. *reason* is an RFC 5280 code."""
        body = {"reason": reason} if reason is not None else None
        return self._http.post(
            f"/certificates/{quote_segment(serial)}/revoke",
            json=with_description(body, description),
            slow=True,
        ).json()

    def request_renewal(
        self,
        filter: dict[str, Any],
        *,
        dry_run: bool = False,
        confirm_count: int | None = None,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Ask the ACME clients to renew the matching certificates now, through ARI.

        *filter*, *dry_run* and *confirm_count* work as in :meth:`bulk_revoke`.
        """
        body: dict[str, Any] = {"filter": filter, "dry_run": dry_run}
        if confirm_count is not None:
            body["confirm_count"] = confirm_count
        return self._http.post(
            "/certificates/request-renewal", json=with_description(body, description)
        ).json()

    def get_pem(self, serial: str) -> str:
        """Download the PEM chain that the ACME client received, leaf first."""
        return self._http.get_text(
            f"/certificates/{quote_segment(serial)}/pem",
            "application/pem-certificate-chain",
        )

    def bulk_revoke(
        self,
        filter: dict[str, Any],
        reason: int | None = None,
        dry_run: bool = False,
        confirm_count: int | None = None,
    ) -> dict[str, Any]:
        """Revoke multiple certificates matching a filter.

        Args:
            filter: Search criteria (account_id, serial_numbers, domain,
                eab_kid, public_key_fingerprint, issued_before, issued_after,
                expiring_before). The server refuses an empty filter and unknown
                keys.
            reason: RFC 5280 revocation reason code.
            dry_run: If True, return matching count without revoking.
            confirm_count: Number of matching certificates, required by the
                server when more than 100 certificates match (run with
                ``dry_run=True`` first to obtain it).

        The server stops after a limited time or number of certificates.  When
        ``remaining`` in the answer is not 0, call again for the others, with
        that number as *confirm_count*.
        """
        body: dict[str, Any] = {"filter": filter, "dry_run": dry_run}
        if reason is not None:
            body["reason"] = reason
        if confirm_count is not None:
            body["confirm_count"] = confirm_count
        return self._http.post(
            "/certificates/bulk-revoke",
            json=body,
        ).json()

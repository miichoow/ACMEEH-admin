"""EAB credentials resource."""

from __future__ import annotations

import builtins
from typing import Any

from acmeeh_admin._http import quote_segment
from acmeeh_admin.resources._base import BaseResource, with_description


def _flag(value: bool | None) -> str | None:
    """Return a boolean as the server reads it in a query."""
    return None if value is None else str(value).lower()


class EabResource(BaseResource):
    """EAB credential management."""

    def list(
        self,
        *,
        kid: str | None = None,
        label: str | None = None,
        revoked: bool | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """List the EAB credentials: all of them without *limit* and *offset*."""
        return self._list(
            "/eab",
            kid=kid,
            label=label,
            revoked=_flag(revoked),
            limit=limit,
            offset=offset,
        )

    def list_all(
        self,
        *,
        kid: str | None = None,
        label: str | None = None,
        revoked: bool | None = None,
        limit: int | None = None,
    ) -> builtins.list[dict[str, Any]]:
        """Fetch every page of EAB credentials (``limit`` sets the page size)."""
        return self._list_all(
            "/eab", kid=kid, label=label, revoked=_flag(revoked), limit=limit
        )

    def create(
        self,
        kid: str,
        label: str = "",
        *,
        max_accounts: int | str | None = None,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Create an EAB credential. Response includes generated HMAC key.

        *max_accounts* is a positive number or ``"unlimited"``; by default the
        credential follows the server's ``acme.eab_reusable``.
        """
        body: dict[str, Any] = {"kid": kid, "label": label}
        if max_accounts is not None:
            body["max_accounts"] = max_accounts
        return self._http.post("/eab", json=with_description(body, description)).json()

    def get(self, cred_id: str) -> dict[str, Any]:
        """Get a specific EAB credential by ID."""
        return self._http.get(f"/eab/{quote_segment(cred_id)}").json()

    def revoke(self, cred_id: str, *, description: str | None = None) -> dict[str, Any]:
        """Revoke an EAB credential and every account created with it."""
        return self._http.post(
            f"/eab/{quote_segment(cred_id)}/revoke",
            json=with_description(None, description),
        ).json()

    def rotate_hmac(
        self, cred_id: str, *, description: str | None = None
    ) -> dict[str, Any]:
        """Replace the HMAC key. The new key is only in this response."""
        return self._http.post(
            f"/eab/{quote_segment(cred_id)}/rotate-hmac",
            json=with_description(None, description),
        ).json()

    def set_max_accounts(
        self,
        cred_id: str,
        max_accounts: int | str | None,
        *,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Set the account limit: a positive number, ``"unlimited"``, or ``None``.

        ``None`` follows the server's ``acme.eab_reusable``.
        """
        return self._http.patch(
            f"/eab/{quote_segment(cred_id)}",
            json=with_description({"max_accounts": max_accounts}, description),
        ).json()

    def set_label(
        self, cred_id: str, label: str, *, description: str | None = None
    ) -> dict[str, Any]:
        """Change the label; an empty one removes it."""
        return self._http.patch(
            f"/eab/{quote_segment(cred_id)}",
            json=with_description({"label": label}, description),
        ).json()

    # -- EAB ↔ identifier linkage --

    def add_identifier(
        self, eab_id: str, identifier_id: str, *, description: str | None = None
    ) -> None:
        """Link an allowed identifier to an EAB credential."""
        self._http.link(
            f"/eab/{quote_segment(eab_id)}/allowed-identifiers/{quote_segment(identifier_id)}",
            json=with_description(None, description),
        )

    def remove_identifier(
        self, eab_id: str, identifier_id: str, *, description: str | None = None
    ) -> None:
        """Unlink an allowed identifier from an EAB credential."""
        self._http.delete(
            f"/eab/{quote_segment(eab_id)}/allowed-identifiers/{quote_segment(identifier_id)}",
            json=with_description(None, description),
        )

    def list_identifiers(
        self, eab_id: str, *, limit: int | None = None, offset: int | None = None
    ) -> builtins.list[dict[str, Any]]:
        """List allowed identifiers linked to an EAB credential.

        All of them without *limit* and *offset*.
        """
        return self._list(
            f"/eab/{quote_segment(eab_id)}/allowed-identifiers",
            limit=limit,
            offset=offset,
        )

    def list_all_identifiers(
        self, eab_id: str, *, limit: int | None = None
    ) -> builtins.list[dict[str, Any]]:
        """Fetch every page of them (``limit`` sets the page size)."""
        return self._list_all(
            f"/eab/{quote_segment(eab_id)}/allowed-identifiers", limit=limit
        )

    # -- EAB ↔ CSR profile linkage --

    def assign_csr_profile(self, eab_id: str, profile_id: str) -> None:
        """Assign a CSR profile to an EAB credential."""
        self._http.link(
            f"/eab/{quote_segment(eab_id)}/csr-profile/{quote_segment(profile_id)}"
        )

    def unassign_csr_profile(self, eab_id: str, profile_id: str) -> None:
        """Remove the CSR profile assignment from an EAB credential."""
        self._http.delete(
            f"/eab/{quote_segment(eab_id)}/csr-profile/{quote_segment(profile_id)}"
        )

    def get_csr_profile(self, eab_id: str) -> dict[str, Any] | None:
        """Get the CSR profile assigned to an EAB credential."""
        return self._http.get(f"/eab/{quote_segment(eab_id)}/csr-profile").json()

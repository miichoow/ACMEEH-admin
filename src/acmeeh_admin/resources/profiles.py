"""CSR profiles resource."""

from __future__ import annotations

import builtins
from typing import Any

from acmeeh_admin._http import quote_segment
from acmeeh_admin.resources._base import BaseResource


class ProfilesResource(BaseResource):
    """CSR profile management and account assignment."""

    def list(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> builtins.list[dict[str, Any]]:
        """List the CSR profiles: all of them without *limit* and *offset*."""
        return self._list("/csr-profiles", limit=limit, offset=offset)

    def list_all(self, *, limit: int | None = None) -> builtins.list[dict[str, Any]]:
        """Fetch every page of CSR profiles (``limit`` sets the page size)."""
        return self._list_all("/csr-profiles", limit=limit)

    def create(
        self,
        name: str,
        profile_data: dict[str, Any],
        description: str = "",
    ) -> dict[str, Any]:
        """Create a new CSR profile."""
        resp = self._http.post(
            "/csr-profiles",
            json={
                "name": name,
                "profile_data": profile_data,
                "description": description,
            },
        )
        return resp.json()

    def get(self, profile_id: str) -> dict[str, Any]:
        """Get a specific CSR profile with associated accounts."""
        return self._http.get(f"/csr-profiles/{quote_segment(profile_id)}").json()

    def update(
        self,
        profile_id: str,
        name: str,
        profile_data: dict[str, Any],
        description: str = "",
    ) -> dict[str, Any]:
        """Update a CSR profile (full replacement)."""
        return self._http.put(
            f"/csr-profiles/{quote_segment(profile_id)}",
            json={
                "name": name,
                "profile_data": profile_data,
                "description": description,
            },
        ).json()

    def delete(self, profile_id: str) -> None:
        """Delete a CSR profile."""
        self._http.delete(f"/csr-profiles/{quote_segment(profile_id)}")

    def validate(self, profile_id: str, csr_b64: str) -> dict[str, Any]:
        """Dry-run validate a CSR against a profile."""
        return self._http.post(
            f"/csr-profiles/{quote_segment(profile_id)}/validate",
            json={"csr": csr_b64},
        ).json()

    def assign_account(
        self,
        profile_id: str,
        account_id: str,
    ) -> None:
        """Assign a CSR profile to an ACME account."""
        self._http.link(
            f"/csr-profiles/{quote_segment(profile_id)}/accounts/{quote_segment(account_id)}",
        )

    def unassign_account(
        self,
        profile_id: str,
        account_id: str,
    ) -> None:
        """Remove a CSR profile assignment from an account."""
        self._http.delete(
            f"/csr-profiles/{quote_segment(profile_id)}/accounts/{quote_segment(account_id)}",
        )

    def get_for_account(
        self,
        account_id: str,
    ) -> dict[str, Any] | None:
        """Get the CSR profile assigned to an ACME account."""
        return self._http.get(
            f"/accounts/{quote_segment(account_id)}/csr-profile",
        ).json()

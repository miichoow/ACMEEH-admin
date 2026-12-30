"""Turn the names people use (kid, domain, username...) into server UUIDs.

The Admin API addresses objects by UUID only.  Its listings carry the unique
names, so the mapping is done here, always by exact match.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any
from uuid import UUID

import idna

from acmeeh_admin._http import quote_segment
from acmeeh_admin.exceptions import (
    AcmeehAdminError,
    AcmeehInvalidArgumentError,
    AcmeehLookupError,
)

if TYPE_CHECKING:
    from acmeeh_admin.client import AcmeehAdminClient

# The only form the server's routes accept.
_UUID_RE = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.IGNORECASE)
# RFC 7638 SHA-256 thumbprint: 32 bytes in unpadded base64url.
_THUMBPRINT_RE = re.compile(r"[A-Za-z0-9_-]{43}")

# The server's default ``admin_api.max_page_size``; it refuses more.
_PAGE_SIZE = 1000
# Accounts named in an error: one kid can have thousands.
_MAX_LISTED = 10


def _is_uuid(value: str) -> bool:
    """Tell whether *value* is already an ID; refuse a value that names nothing."""
    if not value:
        raise AcmeehInvalidArgumentError("An ID or a name must not be empty.")
    quote_segment(value)
    return _UUID_RE.fullmatch(value) is not None


def _only(kind: str, value: str, ids: Iterable[str]) -> str:
    """Return the single ID in *ids* or raise.

    When there is none, *value* may still be an ID written in another UUID form
    (without hyphens, in braces...). Names go first: a kid can look like that.
    """
    unique = list(dict.fromkeys(ids))
    if not unique:
        try:
            return str(UUID(value))
        except ValueError:
            raise AcmeehLookupError(f"No {kind} matches '{value}'.") from None
    if len(unique) > 1:
        raise AcmeehLookupError(
            f"Several {kind}s match '{value}'; use one of these IDs: "
            + ", ".join(unique)
        )
    return unique[0]


def _normalize_dns(value: str) -> str:
    """Return *value* as the server stores it: lower case, A-labels, no final dot."""
    labels = value.strip().lower().removesuffix(".").split(".")
    return ".".join(
        label if label.isascii() else idna.encode(label, uts46=True).decode("ascii")
        for label in labels
    )


def _normalize(kind: str, value: str) -> str:
    """Return an identifier as the server stores it; ``ValueError`` if malformed."""
    if kind == "ip":
        return str(ipaddress.ip_address(value.strip()))
    return _normalize_dns(value)


def _stored_as(row: dict[str, Any], kind: str, normalized: str) -> bool:
    """Tell whether *row* is that identifier, whatever form it was stored in.

    ACMEEH before 2.3 stored values as typed and upgrades leave them so.
    """
    if row["identifier_type"] != kind:
        return False
    try:
        return _normalize(kind, row["identifier_value"]) == normalized
    except ValueError:
        return False


def _split_identifier(value: str) -> tuple[str, str]:
    """Split ``[dns:|ip:]value``; the type is empty when it is not given."""
    prefix, _, rest = value.partition(":")
    if prefix.lower() in ("dns", "ip"):
        return prefix.lower(), rest.strip()
    return "", value.strip()


def _parse_identifier(value: str) -> tuple[str, str]:
    """Return the type and the normalized value of ``[dns:|ip:]value``."""
    kind, text = _split_identifier(value)
    if kind != "dns":
        try:
            return "ip", _normalize("ip", text)
        except ValueError:
            if kind == "ip":
                raise AcmeehLookupError(f"'{text}' is not an IP address.") from None
    try:
        return "dns", _normalize("dns", text)
    except ValueError as exc:
        raise AcmeehLookupError(f"'{text}' is not a domain name: {exc}") from exc


class Resolver:
    """Find the UUID of an object from its unique name.

    A value that is already a UUID is returned unchanged, without a request.
    Raises ``AcmeehLookupError`` when nothing, or more than one object, matches.
    """

    def __init__(self, client: AcmeehAdminClient) -> None:
        self._client = client

    def eab(self, value: str | UUID) -> str:
        """Return the ID of an EAB credential from its kid."""
        value = str(value)
        if _is_uuid(value):
            return value
        # Compared again below: ACMEEH up to 2.5.0 ignores the filter.
        rows = self._client.eab.list(kid=value)
        return _only(
            "EAB credential", value, (r["id"] for r in rows if r["kid"] == value)
        )

    def profile(self, value: str | UUID) -> str:
        """Return the ID of a CSR profile from its name."""
        value = str(value)
        if _is_uuid(value):
            return value
        rows = self._client.profiles.list()
        return _only(
            "CSR profile", value, (r["id"] for r in rows if r["name"] == value)
        )

    def user(self, value: str | UUID) -> str:
        """Return the ID of an admin user from the username."""
        value = str(value)
        if _is_uuid(value):
            return value
        rows = self._client.users.list()
        return _only(
            "admin user", value, (r["id"] for r in rows if r["username"] == value)
        )

    def identifier(self, value: str | UUID) -> str:
        """Return the ID of an allowed identifier from its domain or IP address.

        ``dns:`` or ``ip:`` may precede the value to state its type.
        """
        value = str(value)
        if _is_uuid(value):
            return value
        given, text = _split_identifier(value)
        known = self._listed_identifier(value, text)
        if known is not None:
            return known
        rows = self._client.identifiers.list()
        exact = [r for r in rows if r["identifier_value"] == text]
        try:
            kind, normalized = _parse_identifier(value)
        except AcmeehLookupError:
            # ACMEEH before 2.3 accepted malformed domains.
            found = [r for r in exact if given in ("", r["identifier_type"])]
            if not found:
                raise
            return _only("allowed identifier", value, (r["id"] for r in found))
        # The value as shown by the server goes first: an old entry and its
        # normalized form can both exist.
        found = (
            [r for r in exact if r["identifier_type"] == kind]
            or [r for r in rows if _stored_as(r, kind, normalized)]
            or [r for r in exact if not given]
        )
        return _only("allowed identifier", value, (r["id"] for r in found))

    def _listed_identifier(self, value: str, text: str) -> str | None:
        """Return the ID of an identifier stored exactly as given, if there is one.

        This asks the server for one identifier instead of all of them.  ACMEEH up
        to 2.5.0 ignores the filter, hence the comparison.
        """
        try:
            kind, _ = _parse_identifier(value)
            rows = self._client.identifiers.list(type=kind, value=text)
        except AcmeehLookupError:
            return None
        except AcmeehAdminError as exc:
            if exc.status_code != 400:
                raise
            return None
        for row in rows:
            if (row["identifier_type"], row["identifier_value"]) == (kind, text):
                return row["id"]
        return None

    def _all_accounts(self) -> list[dict[str, Any]]:
        """Read every account, in large pages when the server allows them."""
        try:
            return self._client.accounts.list_all(limit=_PAGE_SIZE)
        except AcmeehAdminError as exc:
            if exc.status_code != 400:
                raise
            return self._client.accounts.list_all()

    def account(self, value: str | UUID) -> str:
        """Return the ID of an ACME account from its JWK thumbprint or EAB kid.

        A kid is accepted only when one account, whatever its status, was
        created with it.  A thumbprint requires reading every account.
        """
        value = str(value)
        if _is_uuid(value):
            return value
        # Compared again here: a server that ignored the filter would return
        # unrelated accounts.
        rows: list[dict[str, Any]] = [
            r
            for r in self._client.accounts.list_all(eab_kid=value)
            if r.get("eab_kid") == value
        ]
        if _THUMBPRINT_RE.fullmatch(value):
            rows += [
                r for r in self._all_accounts() if r.get("jwk_thumbprint") == value
            ]
        found = {r["id"]: r for r in rows}
        if len(found) > 1:
            lines = "".join(
                f"\n  {r['id']}  {r['status']}  {r['created_at']}"
                for r in list(found.values())[:_MAX_LISTED]
            )
            if len(found) > _MAX_LISTED:
                lines += (
                    f"\n  and {len(found) - _MAX_LISTED} more, see "
                    "'accounts list --all --eab-kid'"
                )
            raise AcmeehLookupError(
                f"Several ACME accounts match '{value}'; use one of these IDs:{lines}"
            )
        return _only("ACME account", value, found)

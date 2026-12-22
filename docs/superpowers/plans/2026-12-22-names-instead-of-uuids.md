# Names Instead of UUIDs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let every acmeeh-admin command that takes a UUID also accept the object's unique name (kid, domain or IP, profile name, username, JWK thumbprint).

**Architecture:** A `Resolver`, exposed as `client.resolve`, reads the API's listings and returns the UUID of the single exact match. CLI commands resolve their arguments before their first action. Resource methods and the ACMEEH server do not change.

**Tech Stack:** Python 3.10+, requests, click, idna, pytest, responses, ruff, mypy.

**Spec:** `docs/superpowers/specs/2026-12-22-names-instead-of-uuids-design.md`

## Global Constraints

- Python 3.10 to 3.13; `ruff check`, `ruff format --check` and `mypy` must pass.
- No change in `~/Documents/ACMEEH`.
- A value in UUID form is returned unchanged, without a request.
- Matching is exact and case-sensitive; zero or several matches raise `AcmeehLookupError` before any write.
- An EAB kid stands for an account only when exactly one account, whatever its status, has it.
- Resource methods keep taking UUIDs and make no hidden request.
- Code, comments and README are in English.

The code below was run on a scratch copy of the repository at `b52bb49`: 572 tests passed, 2 skipped, lint and types clean. Diffs are against that commit; `git apply` accepts them.

## File Structure

| File | Responsibility |
|---|---|
| `src/acmeeh_admin/_resolver.py` (new) | Name to UUID lookup, all the matching rules |
| `src/acmeeh_admin/exceptions.py`, `__init__.py`, `client.py` | `AcmeehLookupError`, export, `client.resolve` |
| `src/acmeeh_admin/cli/*.py` | One `client.resolve.<kind>()` call per ID argument or filter |
| `tests/test_resolver.py` (new) | Matching rules, with simulated HTTP |
| `tests/cli/test_resolve.py`, `test_resolve_filters.py` (new) | Commands send the resolved IDs |

## Before Task 1

- [ ] Work directly on `main`. One commit per task, one-line message in English, no co-author line.

---

### Task 1: Resolver in the library

**Files:**
- Create: `src/acmeeh_admin/_resolver.py`
- Modify: `src/acmeeh_admin/exceptions.py`, `src/acmeeh_admin/__init__.py`, `src/acmeeh_admin/client.py`, `pyproject.toml`, `requirements.txt`, `README.md` (Public API block and dependency table)
- Test: `tests/test_resolver.py`

**Interfaces:**
- Consumes: `client.eab.list()`, `client.identifiers.list()`, `client.profiles.list()`, `client.users.list()`, `client.accounts.list_all(eab_kid=...)`, `quote_segment(value)`.
- Produces: `client.resolve.eab(value: str) -> str`, and the same signature for `identifier`, `profile`, `user`, `account`; `AcmeehLookupError(AcmeehInvalidArgumentError)`, exported by `acmeeh_admin`.

- [ ] **Step 1: Write the failing test** in `tests/test_resolver.py`

```python
"""Names (kid, domain, username...) are turned into IDs by exact match."""

from __future__ import annotations

import pytest
import responses
from responses import matchers

from acmeeh_admin import AcmeehInvalidArgumentError, AcmeehLookupError
from tests.conftest import ADMIN_PREFIX

ID1 = "11111111-1111-4111-8111-111111111111"
ID2 = "22222222-2222-4222-8222-222222222222"
THUMBPRINT = "NzbLsXh8uDCcd-6MNwXF4W_7noWXFZAfHkxZsRGC9Xs"
KINDS = ("eab", "identifier", "profile", "user", "account")


def account(id_, kid=None, thumbprint="t", status="valid"):
    return {
        "id": id_,
        "eab_kid": kid,
        "jwk_thumbprint": thumbprint,
        "status": status,
        "created_at": "2026-01-01T00:00:00+00:00",
    }


@pytest.mark.parametrize("kind", KINDS)
def test_uuid_is_returned_without_a_request(client, mocked_responses, kind):
    assert getattr(client.resolve, kind)(ID1) == ID1
    assert len(mocked_responses.calls) == 0


@pytest.mark.parametrize("kind", KINDS)
def test_empty_value_is_refused_without_a_request(client, mocked_responses, kind):
    with pytest.raises(AcmeehInvalidArgumentError):
        getattr(client.resolve, kind)("")
    assert len(mocked_responses.calls) == 0


@pytest.mark.parametrize(
    ("kind", "path", "field"),
    [
        ("eab", "/eab", "kid"),
        ("profile", "/csr-profiles", "name"),
        ("user", "/users", "username"),
    ],
)
def test_name_is_matched_exactly(client, mocked_responses, kind, path, field):
    mocked_responses.add(
        responses.GET,
        ADMIN_PREFIX + path,
        json=[{"id": ID1, field: "web-01"}, {"id": ID2, field: "web"}],
    )
    resolve = getattr(client.resolve, kind)
    assert resolve("web") == ID2
    for wrong in ("we", "WEB", "web "):
        with pytest.raises(AcmeehLookupError, match="No .* matches"):
            resolve(wrong)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("example.com", ID1),
        ("dns:Example.COM.", ID1),
        ("*.bücher.example", ID2),
        ("2001:DB8:0::1", "v6"),
        ("ip:2001:db8::1", "v6"),
        ("10.0.0.1", "v4"),
    ],
)
def test_identifier_is_normalized_like_the_server(
    client, mocked_responses, value, expected
):
    rows = [
        (ID1, "dns", "example.com"),
        (ID2, "dns", "*.xn--bcher-kva.example"),
        ("v6", "ip", "2001:db8::1"),
        ("v4", "ip", "10.0.0.1"),
    ]
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/allowed-identifiers",
        json=[
            {"id": i, "identifier_type": t, "identifier_value": v} for i, t, v in rows
        ],
    )
    assert client.resolve.identifier(value) == expected


def test_wildcard_and_base_domain_are_distinct(client, mocked_responses):
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/allowed-identifiers",
        json=[
            {
                "id": ID1,
                "identifier_type": "dns",
                "identifier_value": "*.example.com",
            }
        ],
    )
    with pytest.raises(AcmeehLookupError):
        client.resolve.identifier("example.com")


@pytest.mark.parametrize("value", ["ip:example.com", "dns:bü\u2028cher.example"])
def test_malformed_identifier_is_refused_without_a_request(
    client, mocked_responses, value
):
    with pytest.raises(AcmeehLookupError, match="is not"):
        client.resolve.identifier(value)
    assert len(mocked_responses.calls) == 0


def add_accounts(rsps, rows, **query):
    rsps.add(
        responses.GET,
        f"{ADMIN_PREFIX}/accounts",
        json=rows,
        match=[matchers.query_param_matcher(query)],
    )


def test_account_by_kid(client, mocked_responses):
    add_accounts(mocked_responses, [account(ID1, "web")], eab_kid="web")
    assert client.resolve.account("web") == ID1


def test_account_by_kid_ignores_rows_of_another_kid(client, mocked_responses):
    add_accounts(mocked_responses, [account(ID1, "other")], eab_kid="web")
    with pytest.raises(AcmeehLookupError, match="No ACME account"):
        client.resolve.account("web")


def test_kid_with_several_accounts_is_refused_and_lists_them(client, mocked_responses):
    rows = [account(ID1, "web"), account(ID2, "web", status="revoked")]
    add_accounts(mocked_responses, rows, eab_kid="web")
    with pytest.raises(AcmeehLookupError) as exc:
        client.resolve.account("web")
    text = str(exc.value)
    assert f"{ID1}  valid  2026-01-01" in text
    assert f"{ID2}  revoked  2026-01-01" in text


def test_account_by_thumbprint_reads_every_page(client, mocked_responses):
    add_accounts(mocked_responses, [], eab_kid=THUMBPRINT)
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/accounts",
        json=[account(ID1)],
        headers={"Link": f'<{ADMIN_PREFIX}/accounts?limit=1&offset=1>;rel="next"'},
        match=[matchers.query_param_matcher({})],
    )
    add_accounts(
        mocked_responses,
        [account(ID2, thumbprint=THUMBPRINT)],
        limit="1",
        offset="1",
    )
    assert client.resolve.account(THUMBPRINT) == ID2


def test_kid_equal_to_another_accounts_thumbprint_is_refused(client, mocked_responses):
    first, second = account(ID1, THUMBPRINT), account(ID2, thumbprint=THUMBPRINT)
    add_accounts(mocked_responses, [first], eab_kid=THUMBPRINT)
    add_accounts(mocked_responses, [first, second])
    with pytest.raises(AcmeehLookupError, match="Several ACME accounts"):
        client.resolve.account(THUMBPRINT)
```

- [ ] **Step 2: Run it to see it fail**

Run: `pytest -q tests/test_resolver.py`
Expected: collection error, `cannot import name 'AcmeehLookupError'`

- [ ] **Step 3: Add the exception, the export, the attribute and the dependency**

`idna` already comes with `requests`; it is declared because it is now imported directly.

```diff
diff --git a/pyproject.toml b/pyproject.toml
index 4f97b04..dc46723 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -28,6 +28,7 @@ classifiers = [
 dependencies = [
     "requests>=2.28,<3",
     "click>=8.1,<9",
+    "idna>=2.5,<4",
 ]
 
 [project.optional-dependencies]
diff --git a/requirements.txt b/requirements.txt
index 361e1b7..6d532d9 100644
--- a/requirements.txt
+++ b/requirements.txt
@@ -1,2 +1,3 @@
 requests>=2.28,<3
 click>=8.1,<9
+idna>=2.5,<4
diff --git a/src/acmeeh_admin/__init__.py b/src/acmeeh_admin/__init__.py
index cda642c..63338a5 100644
--- a/src/acmeeh_admin/__init__.py
+++ b/src/acmeeh_admin/__init__.py
@@ -7,6 +7,7 @@ from acmeeh_admin.exceptions import (
     AcmeehConnectionError,
     AcmeehExportTruncatedWarning,
     AcmeehInvalidArgumentError,
+    AcmeehLookupError,
 )
 
 __version__ = "1.1.0"
@@ -17,5 +18,6 @@ __all__ = [
     "AcmeehConnectionError",
     "AcmeehExportTruncatedWarning",
     "AcmeehInvalidArgumentError",
+    "AcmeehLookupError",
     "__version__",
 ]
diff --git a/src/acmeeh_admin/client.py b/src/acmeeh_admin/client.py
index e31b954..48f3dd3 100644
--- a/src/acmeeh_admin/client.py
+++ b/src/acmeeh_admin/client.py
@@ -5,6 +5,7 @@ from __future__ import annotations
 from typing import Any
 
 from acmeeh_admin._http import HttpSession
+from acmeeh_admin._resolver import Resolver
 from acmeeh_admin.resources.accounts import AccountsResource
 from acmeeh_admin.resources.audit import AuditResource
 from acmeeh_admin.resources.auth import AuthResource
@@ -60,6 +61,7 @@ class AcmeehAdminClient:
         self.notifications = NotificationsResource(self._http)
         self.crl = CrlResource(self._http)
         self.maintenance = MaintenanceResource(self._http)
+        self.resolve = Resolver(self)
 
     def login(self, username: str, password: str) -> dict[str, Any]:
         """Authenticate and store the token for subsequent requests."""
diff --git a/src/acmeeh_admin/exceptions.py b/src/acmeeh_admin/exceptions.py
index b37a756..ed8af59 100644
--- a/src/acmeeh_admin/exceptions.py
+++ b/src/acmeeh_admin/exceptions.py
@@ -44,5 +44,9 @@ class AcmeehInvalidArgumentError(ValueError):
     """Raised before any request is sent when an argument cannot be used in a URL path."""
 
 
+class AcmeehLookupError(AcmeehInvalidArgumentError):
+    """Raised when a name matches no object, or more than one."""
+
+
 class AcmeehExportTruncatedWarning(UserWarning):
     """The server cut an audit-log export at its cap: the oldest entries are missing."""
```

- [ ] **Step 4: Create `src/acmeeh_admin/_resolver.py`**

```python
"""Turn the names people use (kid, domain, username...) into server UUIDs.

The Admin API addresses objects by UUID only.  Its listings carry the unique
names, so the mapping is done here, always by exact match.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

import idna

from acmeeh_admin._http import quote_segment
from acmeeh_admin.exceptions import AcmeehLookupError

if TYPE_CHECKING:
    from acmeeh_admin.client import AcmeehAdminClient

# The only form the server's routes accept.
_UUID_RE = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.IGNORECASE)
# RFC 7638 SHA-256 thumbprint: 32 bytes in unpadded base64url.
_THUMBPRINT_RE = re.compile(r"[A-Za-z0-9_-]{43}")


def _is_uuid(value: str) -> bool:
    """Tell whether *value* is already an ID; refuse a value that names nothing."""
    quote_segment(value)
    return _UUID_RE.fullmatch(value) is not None


def _only(kind: str, value: str, ids: Iterable[str]) -> str:
    """Return the single ID in *ids* or raise."""
    unique = list(dict.fromkeys(ids))
    if not unique:
        raise AcmeehLookupError(f"No {kind} matches '{value}'.")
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


def _parse_identifier(value: str) -> tuple[str, str]:
    """Split ``[dns:|ip:]value`` into the type and the value stored by the server."""
    prefix, _, rest = value.partition(":")
    kind = prefix.lower()
    if kind not in ("dns", "ip"):
        kind, rest = "", value
    if kind != "dns":
        try:
            return "ip", str(ipaddress.ip_address(rest.strip()))
        except ValueError:
            if kind == "ip":
                raise AcmeehLookupError(f"'{rest}' is not an IP address.") from None
    try:
        return "dns", _normalize_dns(rest)
    except idna.IDNAError as exc:
        raise AcmeehLookupError(f"'{rest}' is not a domain name: {exc}") from exc


class Resolver:
    """Find the UUID of an object from its unique name.

    A value that is already a UUID is returned unchanged, without a request.
    Raises ``AcmeehLookupError`` when nothing, or more than one object, matches.
    """

    def __init__(self, client: AcmeehAdminClient) -> None:
        self._client = client

    def eab(self, value: str) -> str:
        """Return the ID of an EAB credential from its kid."""
        if _is_uuid(value):
            return value
        rows = self._client.eab.list()
        return _only(
            "EAB credential", value, (r["id"] for r in rows if r["kid"] == value)
        )

    def profile(self, value: str) -> str:
        """Return the ID of a CSR profile from its name."""
        if _is_uuid(value):
            return value
        rows = self._client.profiles.list()
        return _only(
            "CSR profile", value, (r["id"] for r in rows if r["name"] == value)
        )

    def user(self, value: str) -> str:
        """Return the ID of an admin user from the username."""
        if _is_uuid(value):
            return value
        rows = self._client.users.list()
        return _only(
            "admin user", value, (r["id"] for r in rows if r["username"] == value)
        )

    def identifier(self, value: str) -> str:
        """Return the ID of an allowed identifier from its domain or IP address.

        ``dns:`` or ``ip:`` may precede the value to state its type.
        """
        if _is_uuid(value):
            return value
        wanted = _parse_identifier(value)
        rows = self._client.identifiers.list()
        return _only(
            "allowed identifier",
            value,
            (
                r["id"]
                for r in rows
                if (r["identifier_type"], r["identifier_value"]) == wanted
            ),
        )

    def account(self, value: str) -> str:
        """Return the ID of an ACME account from its JWK thumbprint or EAB kid.

        A kid is accepted only when one account, whatever its status, was
        created with it.  A thumbprint requires reading every account.
        """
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
                r
                for r in self._client.accounts.list_all()
                if r.get("jwk_thumbprint") == value
            ]
        found = {r["id"]: r for r in rows}
        if len(found) > 1:
            lines = "".join(
                f"\n  {r['id']}  {r['status']}  {r['created_at']}"
                for r in found.values()
            )
            raise AcmeehLookupError(
                f"Several ACME accounts match '{value}'; use one of these IDs:{lines}"
            )
        return _only("ACME account", value, found)
```

- [ ] **Step 5: List the new export and dependency in `README.md`**

`tests/test_readme.py` fails if an export is missing. In the import block of "Public API", after `AcmeehInvalidArgumentError`:

```python
    AcmeehLookupError,          # Name that matches no object, or several
```

In the "Dependencies" table, after `click`:

```markdown
| `idna`     | >= 2.5, < 4  | Domain names  |
```

- [ ] **Step 6: Run the tests**

Run: `pytest -q tests/test_resolver.py tests/test_readme.py`
Expected: all pass

- [ ] **Step 7: Commit**

```bash
git add src/acmeeh_admin tests/test_resolver.py pyproject.toml requirements.txt README.md
git commit -m "Add client.resolve to find IDs from unique names"
```

---

### Task 2: Names as command arguments

**Files:**
- Modify: `src/acmeeh_admin/cli/eab.py`, `src/acmeeh_admin/cli/identifiers.py`, `src/acmeeh_admin/cli/profiles.py`, `src/acmeeh_admin/cli/users.py`, `src/acmeeh_admin/cli/accounts.py`
- Modify: `tests/cli/conftest.py`, `tests/test_redirects.py`
- Test: `tests/cli/test_resolve.py`

**Interfaces:**
- Consumes: `client.resolve.<kind>(value) -> str` and `AcmeehLookupError` from Task 1.
- Produces: the `named` pytest fixture in `tests/cli/conftest.py`, a mocked client whose resolver answers `"<kind>-id"`; Task 3 uses it.

- [ ] **Step 1: Prepare the fixtures**

Existing CLI tests pass short fake IDs such as `eab-1`: by default the mocked resolver returns its argument. `test_cli_reports_the_redirect` uses the real client, so its fake ID becomes a UUID.

```diff
diff --git a/tests/cli/conftest.py b/tests/cli/conftest.py
index f13b65d..7a3f7d6 100644
--- a/tests/cli/conftest.py
+++ b/tests/cli/conftest.py
@@ -33,8 +33,30 @@ def runner():
 
 @pytest.fixture
 def mock_client():
-    """Return a fully-mocked AcmeehAdminClient instance."""
-    return MagicMock()
+    """Return a fully-mocked AcmeehAdminClient instance.
+
+    Every reference resolves to itself; see test_resolve.py for real lookups.
+    """
+    client = MagicMock()
+    for kind in ("eab", "identifier", "profile", "user", "account"):
+        getattr(client.resolve, kind).side_effect = lambda value: value
+    return client
+
+
+@pytest.fixture
+def named(mock_client):
+    """Client whose resolver answers ``<kind>-id`` for every name."""
+    for kind in ("eab", "identifier", "profile", "user", "account"):
+        method = getattr(mock_client.resolve, kind)
+        method.side_effect = None
+        method.return_value = f"{kind}-id"
+    mock_client.eab.set_max_accounts.return_value = {
+        "effective_max_accounts": None,
+        "active_accounts": 0,
+        "accounts_registered": 0,
+    }
+    mock_client.eab.get_csr_profile.return_value = {"id": "linked-id"}
+    return mock_client
 
 
 @pytest.fixture
diff --git a/tests/test_redirects.py b/tests/test_redirects.py
index 88a1488..6fb4b32 100644
--- a/tests/test_redirects.py
+++ b/tests/test_redirects.py
@@ -69,9 +69,10 @@ def test_redirected_read_is_followed(mocked_responses, status):
 
 
 def test_cli_reports_the_redirect(cli_runner, mocked_responses):
-    _redirect(mocked_responses, "DELETE", "/users/u1", 302)
+    user_id = "11111111-1111-4111-8111-111111111111"
+    _redirect(mocked_responses, "DELETE", f"/users/{user_id}", 302)
     result = cli_runner.invoke(
-        cli, ["--server", BASE, "--token", "tok", "users", "delete", "u1", "--yes"]
+        cli, ["--server", BASE, "--token", "tok", "users", "delete", user_id, "--yes"]
     )
     assert result.exit_code == 1
     assert "User deleted" not in result.output
```

- [ ] **Step 2: Write the failing test** in `tests/cli/test_resolve.py`

```python
"""Commands accept names and send the matching IDs."""

from __future__ import annotations

import pytest

from acmeeh_admin import AcmeehLookupError


@pytest.mark.parametrize(
    ("command", "target", "ids"),
    [
        ("eab get web", "eab.get", ["eab-id"]),
        ("eab revoke web", "eab.revoke", ["eab-id"]),
        ("eab rotate-hmac web", "eab.rotate_hmac", ["eab-id"]),
        (
            "eab set-policy web --max-accounts 2",
            "eab.set_max_accounts",
            ["eab-id", 2],
        ),
        (
            "eab add-identifier web a.lu",
            "eab.add_identifier",
            ["eab-id", "identifier-id"],
        ),
        (
            "eab remove-identifier web a.lu",
            "eab.remove_identifier",
            ["eab-id", "identifier-id"],
        ),
        ("eab list-identifiers web", "eab.list_identifiers", ["eab-id"]),
        (
            "eab assign-profile web srv",
            "eab.assign_csr_profile",
            ["eab-id", "profile-id"],
        ),
        (
            "eab unassign-profile web",
            "eab.unassign_csr_profile",
            ["eab-id", "linked-id"],
        ),
        ("eab get-profile web", "eab.get_csr_profile", ["eab-id"]),
        ("identifiers get a.lu", "identifiers.get", ["identifier-id"]),
        ("identifiers delete a.lu --yes", "identifiers.delete", ["identifier-id"]),
        (
            "identifiers add-account a.lu web",
            "identifiers.add_account",
            ["identifier-id", "account-id"],
        ),
        (
            "identifiers remove-account a.lu web",
            "identifiers.remove_account",
            ["identifier-id", "account-id"],
        ),
        (
            "identifiers list-for-account web",
            "identifiers.list_for_account",
            ["account-id"],
        ),
        ("profiles get srv", "profiles.get", ["profile-id"]),
        (
            "profiles update srv new {} --description d",
            "profiles.update",
            ["profile-id", "new", {}, "d"],
        ),
        ("profiles delete srv --yes", "profiles.delete", ["profile-id"]),
        ("profiles validate srv Q1NS", "profiles.validate", ["profile-id", "Q1NS"]),
        (
            "profiles assign-account srv web",
            "profiles.assign_account",
            ["profile-id", "account-id"],
        ),
        (
            "profiles unassign-account srv web",
            "profiles.unassign_account",
            ["profile-id", "account-id"],
        ),
        (
            "profiles get-for-account web",
            "profiles.get_for_account",
            ["account-id"],
        ),
        ("users get dupont", "users.get", ["user-id"]),
        ("users delete dupont --yes", "users.delete", ["user-id"]),
        ("accounts get web", "accounts.get", ["account-id"]),
        ("accounts revoke web --yes", "accounts.revoke", ["account-id"]),
    ],
)
def test_names_become_ids(invoke, named, command, target, ids):
    group, name = target.split(".")
    result = invoke("--format", "json", *command.split())
    getattr(getattr(named, group), name).assert_called_once_with(*ids)
    assert "Error" not in result.output


def test_users_update(invoke, named):
    invoke("--format", "json", "users", "update", "dupont", "--disabled")
    named.resolve.user.assert_called_once_with("dupont")
    named.users.update.assert_called_once_with("user-id", enabled=False)


def test_nothing_is_changed_when_a_name_is_ambiguous(invoke, named):
    named.resolve.account.side_effect = AcmeehLookupError("Several ACME accounts")
    result = invoke("accounts", "revoke", "web", "--yes")
    assert result.exit_code == 1
    assert "Error: Several ACME accounts" in result.output
    named.accounts.revoke.assert_not_called()
```

- [ ] **Step 3: Run it to see it fail**

Run: `pytest -q tests/cli/test_resolve.py`
Expected: FAIL, the mocks receive `web` instead of `eab-id`

- [ ] **Step 4: Resolve the arguments in the five command groups**

```diff
diff --git a/src/acmeeh_admin/cli/accounts.py b/src/acmeeh_admin/cli/accounts.py
index 5771f9f..3cb69c1 100644
--- a/src/acmeeh_admin/cli/accounts.py
+++ b/src/acmeeh_admin/cli/accounts.py
@@ -89,18 +89,19 @@ def list_accounts(
 
 
 @accounts.command()
-@click.argument("account_id")
+@click.argument("account_id", metavar="ACCOUNT")
 @handle_errors
 @pass_client
 @click.pass_context
 def get(ctx, client: AcmeehAdminClient, account_id: str):
-    """Get an ACME account by ID."""
+    """Get an ACME account."""
+    account_id = client.resolve.account(account_id)
     data = client.accounts.get(account_id)
     output(data, get_format(ctx))
 
 
 @accounts.command()
-@click.argument("account_id")
+@click.argument("account_id", metavar="ACCOUNT")
 @click.option("--reason", default=None, help="Reason sent to the server's security log")
 @description_option
 @click.confirmation_option(
@@ -117,6 +118,7 @@ def revoke(
     description: str | None,
 ):
     """Revoke an ACME account."""
+    account_id = client.resolve.account(account_id)
     data = client.accounts.revoke(
         account_id, **given(reason=reason, description=description)
     )
diff --git a/src/acmeeh_admin/cli/eab.py b/src/acmeeh_admin/cli/eab.py
index 83b1a3a..c8968b8 100644
--- a/src/acmeeh_admin/cli/eab.py
+++ b/src/acmeeh_admin/cli/eab.py
@@ -105,36 +105,39 @@ def create(
 
 
 @eab.command()
-@click.argument("cred_id")
+@click.argument("cred_id", metavar="EAB")
 @handle_errors
 @pass_client
 @click.pass_context
 def get(ctx, client: AcmeehAdminClient, cred_id: str):
     """Get a specific EAB credential."""
+    cred_id = client.resolve.eab(cred_id)
     data = client.eab.get(cred_id)
     output(data, get_format(ctx))
 
 
 @eab.command()
-@click.argument("cred_id")
+@click.argument("cred_id", metavar="EAB")
 @description_option
 @handle_errors
 @pass_client
 @click.pass_context
 def revoke(ctx, client: AcmeehAdminClient, cred_id: str, description: str | None):
     """Revoke an EAB credential and every account created with it."""
+    cred_id = client.resolve.eab(cred_id)
     data = client.eab.revoke(cred_id, **given(description=description))
     output(data, get_format(ctx))
 
 
 @eab.command("rotate-hmac")
-@click.argument("cred_id")
+@click.argument("cred_id", metavar="EAB")
 @description_option
 @handle_errors
 @pass_client
 @click.pass_context
 def rotate_hmac(ctx, client: AcmeehAdminClient, cred_id: str, description: str | None):
     """Replace the HMAC key. The new key is shown only once."""
+    cred_id = client.resolve.eab(cred_id)
     data = client.eab.rotate_hmac(cred_id, **given(description=description))
     output(data, get_format(ctx))
     click.echo(
@@ -146,7 +149,7 @@ def rotate_hmac(ctx, client: AcmeehAdminClient, cred_id: str, description: str |
 
 
 @eab.command("set-policy")
-@click.argument("cred_id")
+@click.argument("cred_id", metavar="EAB")
 @click.option(
     "--max-accounts",
     type=_MaxAccounts(allow_default=True),
@@ -165,6 +168,7 @@ def set_policy(
     description: str | None,
 ):
     """Set how many accounts may be created. Never revokes an account."""
+    cred_id = client.resolve.eab(cred_id)
     data = client.eab.set_max_accounts(
         cred_id,
         None if max_accounts == "default" else max_accounts,
@@ -190,8 +194,8 @@ def set_policy(
 
 
 @eab.command("add-identifier")
-@click.argument("eab_id")
-@click.argument("identifier_id")
+@click.argument("eab_id", metavar="EAB")
+@click.argument("identifier_id", metavar="IDENTIFIER")
 @description_option
 @handle_errors
 @pass_client
@@ -204,13 +208,15 @@ def add_identifier(
     description: str | None,
 ):
     """Link an allowed identifier to an EAB credential."""
+    eab_id = client.resolve.eab(eab_id)
+    identifier_id = client.resolve.identifier(identifier_id)
     client.eab.add_identifier(eab_id, identifier_id, **given(description=description))
     click.echo("OK")
 
 
 @eab.command("remove-identifier")
-@click.argument("eab_id")
-@click.argument("identifier_id")
+@click.argument("eab_id", metavar="EAB")
+@click.argument("identifier_id", metavar="IDENTIFIER")
 @description_option
 @handle_errors
 @pass_client
@@ -223,6 +229,8 @@ def remove_identifier(
     description: str | None,
 ):
     """Unlink an allowed identifier from an EAB credential."""
+    eab_id = client.resolve.eab(eab_id)
+    identifier_id = client.resolve.identifier(identifier_id)
     client.eab.remove_identifier(
         eab_id, identifier_id, **given(description=description)
     )
@@ -230,12 +238,13 @@ def remove_identifier(
 
 
 @eab.command("list-identifiers")
-@click.argument("eab_id")
+@click.argument("eab_id", metavar="EAB")
 @handle_errors
 @pass_client
 @click.pass_context
 def list_identifiers(ctx, client: AcmeehAdminClient, eab_id: str):
     """List allowed identifiers linked to an EAB credential."""
+    eab_id = client.resolve.eab(eab_id)
     data = client.eab.list_identifiers(eab_id)
     output(
         data,
@@ -248,24 +257,27 @@ def list_identifiers(ctx, client: AcmeehAdminClient, eab_id: str):
 
 
 @eab.command("assign-profile")
-@click.argument("eab_id")
-@click.argument("profile_id")
+@click.argument("eab_id", metavar="EAB")
+@click.argument("profile_id", metavar="PROFILE")
 @handle_errors
 @pass_client
 @click.pass_context
 def assign_profile(ctx, client: AcmeehAdminClient, eab_id: str, profile_id: str):
     """Assign a CSR profile to an EAB credential."""
+    eab_id = client.resolve.eab(eab_id)
+    profile_id = client.resolve.profile(profile_id)
     client.eab.assign_csr_profile(eab_id, profile_id)
     click.echo("OK")
 
 
 @eab.command("unassign-profile")
-@click.argument("eab_id")
+@click.argument("eab_id", metavar="EAB")
 @handle_errors
 @pass_client
 @click.pass_context
 def unassign_profile(ctx, client: AcmeehAdminClient, eab_id: str):
     """Remove the CSR profile assignment from an EAB credential."""
+    eab_id = client.resolve.eab(eab_id)
     profile = client.eab.get_csr_profile(eab_id)
     if profile is None:
         click.echo("No CSR profile assigned to this EAB credential.")
@@ -275,12 +287,13 @@ def unassign_profile(ctx, client: AcmeehAdminClient, eab_id: str):
 
 
 @eab.command("get-profile")
-@click.argument("eab_id")
+@click.argument("eab_id", metavar="EAB")
 @handle_errors
 @pass_client
 @click.pass_context
 def get_profile(ctx, client: AcmeehAdminClient, eab_id: str):
     """Get the CSR profile assigned to an EAB credential."""
+    eab_id = client.resolve.eab(eab_id)
     data = client.eab.get_csr_profile(eab_id)
     if data is None and get_format(ctx) != "json":
         click.echo("No CSR profile assigned.")
diff --git a/src/acmeeh_admin/cli/identifiers.py b/src/acmeeh_admin/cli/identifiers.py
index aaec796..a04755a 100644
--- a/src/acmeeh_admin/cli/identifiers.py
+++ b/src/acmeeh_admin/cli/identifiers.py
@@ -56,31 +56,33 @@ def create(
 
 
 @identifiers.command()
-@click.argument("identifier_id")
+@click.argument("identifier_id", metavar="IDENTIFIER")
 @handle_errors
 @pass_client
 @click.pass_context
 def get(ctx, client: AcmeehAdminClient, identifier_id: str):
     """Get an allowed identifier."""
+    identifier_id = client.resolve.identifier(identifier_id)
     data = client.identifiers.get(identifier_id)
     output(data, get_format(ctx))
 
 
 @identifiers.command()
-@click.argument("identifier_id")
+@click.argument("identifier_id", metavar="IDENTIFIER")
 @click.confirmation_option(prompt="Are you sure?")
 @description_option
 @handle_errors
 @pass_client
 def delete(client: AcmeehAdminClient, identifier_id: str, description: str | None):
     """Delete an allowed identifier."""
+    identifier_id = client.resolve.identifier(identifier_id)
     client.identifiers.delete(identifier_id, **given(description=description))
     click.echo("Identifier deleted.")
 
 
 @identifiers.command("add-account")
-@click.argument("identifier_id")
-@click.argument("account_id")
+@click.argument("identifier_id", metavar="IDENTIFIER")
+@click.argument("account_id", metavar="ACCOUNT")
 @description_option
 @handle_errors
 @pass_client
@@ -91,6 +93,8 @@ def add_account(
     description: str | None,
 ):
     """Associate an identifier with an ACME account."""
+    identifier_id = client.resolve.identifier(identifier_id)
+    account_id = client.resolve.account(account_id)
     client.identifiers.add_account(
         identifier_id, account_id, **given(description=description)
     )
@@ -98,8 +102,8 @@ def add_account(
 
 
 @identifiers.command("remove-account")
-@click.argument("identifier_id")
-@click.argument("account_id")
+@click.argument("identifier_id", metavar="IDENTIFIER")
+@click.argument("account_id", metavar="ACCOUNT")
 @description_option
 @handle_errors
 @pass_client
@@ -110,6 +114,8 @@ def remove_account(
     description: str | None,
 ):
     """Remove an identifier-account association."""
+    identifier_id = client.resolve.identifier(identifier_id)
+    account_id = client.resolve.account(account_id)
     client.identifiers.remove_account(
         identifier_id, account_id, **given(description=description)
     )
@@ -117,12 +123,13 @@ def remove_account(
 
 
 @identifiers.command("list-for-account")
-@click.argument("account_id")
+@click.argument("account_id", metavar="ACCOUNT")
 @handle_errors
 @pass_client
 @click.pass_context
 def list_for_account(ctx, client: AcmeehAdminClient, account_id: str):
     """List allowed identifiers for an ACME account."""
+    account_id = client.resolve.account(account_id)
     data = client.identifiers.list_for_account(account_id)
     output(
         data,
diff --git a/src/acmeeh_admin/cli/profiles.py b/src/acmeeh_admin/cli/profiles.py
index ffe447f..3ab4f33 100644
--- a/src/acmeeh_admin/cli/profiles.py
+++ b/src/acmeeh_admin/cli/profiles.py
@@ -51,18 +51,19 @@ def create(
 
 
 @profiles.command()
-@click.argument("profile_id")
+@click.argument("profile_id", metavar="PROFILE")
 @handle_errors
 @pass_client
 @click.pass_context
 def get(ctx, client: AcmeehAdminClient, profile_id: str):
     """Get a specific CSR profile."""
+    profile_id = client.resolve.profile(profile_id)
     data = client.profiles.get(profile_id)
     output(data, get_format(ctx))
 
 
 @profiles.command()
-@click.argument("profile_id")
+@click.argument("profile_id", metavar="PROFILE")
 @click.argument("name")
 @click.argument("profile_data_json", callback=json_object)
 @click.option(
@@ -82,6 +83,7 @@ def update(
     description: str | None,
 ):
     """Update a CSR profile (full replacement of name and data)."""
+    profile_id = client.resolve.profile(profile_id)
     if description is None:
         # The API replaces the whole profile: resend the current description
         # instead of silently clearing it.
@@ -91,57 +93,64 @@ def update(
 
 
 @profiles.command()
-@click.argument("profile_id")
+@click.argument("profile_id", metavar="PROFILE")
 @click.confirmation_option(prompt="Are you sure?")
 @handle_errors
 @pass_client
 def delete(client: AcmeehAdminClient, profile_id: str):
     """Delete a CSR profile."""
+    profile_id = client.resolve.profile(profile_id)
     client.profiles.delete(profile_id)
     click.echo("Profile deleted.")
 
 
 @profiles.command()
-@click.argument("profile_id")
+@click.argument("profile_id", metavar="PROFILE")
 @click.argument("csr_b64")
 @handle_errors
 @pass_client
 @click.pass_context
 def validate(ctx, client: AcmeehAdminClient, profile_id: str, csr_b64: str):
     """Validate a CSR against a profile (dry run)."""
+    profile_id = client.resolve.profile(profile_id)
     data = client.profiles.validate(profile_id, csr_b64)
     output(data, get_format(ctx))
 
 
 @profiles.command("assign-account")
-@click.argument("profile_id")
-@click.argument("account_id")
+@click.argument("profile_id", metavar="PROFILE")
+@click.argument("account_id", metavar="ACCOUNT")
 @handle_errors
 @pass_client
 def assign_account(client: AcmeehAdminClient, profile_id: str, account_id: str):
     """Assign a CSR profile to an ACME account."""
+    profile_id = client.resolve.profile(profile_id)
+    account_id = client.resolve.account(account_id)
     client.profiles.assign_account(profile_id, account_id)
     click.echo("Profile assigned.")
 
 
 @profiles.command("unassign-account")
-@click.argument("profile_id")
-@click.argument("account_id")
+@click.argument("profile_id", metavar="PROFILE")
+@click.argument("account_id", metavar="ACCOUNT")
 @handle_errors
 @pass_client
 def unassign_account(client: AcmeehAdminClient, profile_id: str, account_id: str):
     """Remove a CSR profile assignment from an account."""
+    profile_id = client.resolve.profile(profile_id)
+    account_id = client.resolve.account(account_id)
     client.profiles.unassign_account(profile_id, account_id)
     click.echo("Profile unassigned.")
 
 
 @profiles.command("get-for-account")
-@click.argument("account_id")
+@click.argument("account_id", metavar="ACCOUNT")
 @handle_errors
 @pass_client
 @click.pass_context
 def get_for_account(ctx, client: AcmeehAdminClient, account_id: str):
     """Get the CSR profile assigned to an ACME account."""
+    account_id = client.resolve.account(account_id)
     data = client.profiles.get_for_account(account_id)
     if data is None and get_format(ctx) != "json":
         click.echo("No profile assigned.")
diff --git a/src/acmeeh_admin/cli/users.py b/src/acmeeh_admin/cli/users.py
index f28fb9f..7d6b490 100644
--- a/src/acmeeh_admin/cli/users.py
+++ b/src/acmeeh_admin/cli/users.py
@@ -41,18 +41,19 @@ def create(ctx, client: AcmeehAdminClient, username: str, email: str, role: str)
 
 
 @users.command()
-@click.argument("user_id")
+@click.argument("user_id", metavar="USER")
 @handle_errors
 @pass_client
 @click.pass_context
 def get(ctx, client: AcmeehAdminClient, user_id: str):
     """Get a specific admin user."""
+    user_id = client.resolve.user(user_id)
     data = client.users.get(user_id)
     output(data, get_format(ctx))
 
 
 @users.command()
-@click.argument("user_id")
+@click.argument("user_id", metavar="USER")
 @click.option("--enabled/--disabled", default=None, help="Enable or disable the user")
 @click.option("--role", default=None, help="New role: admin or auditor")
 @handle_errors
@@ -71,17 +72,19 @@ def update(
         raise click.UsageError(
             "Nothing to update: pass --enabled/--disabled and/or --role."
         )
+    user_id = client.resolve.user(user_id)
     data = client.users.update(user_id, **kwargs)
     output(data, get_format(ctx))
 
 
 @users.command()
-@click.argument("user_id")
+@click.argument("user_id", metavar="USER")
 @click.confirmation_option(prompt="Are you sure you want to delete this user?")
 @handle_errors
 @pass_client
 def delete(client: AcmeehAdminClient, user_id: str):
     """Delete an admin user."""
+    user_id = client.resolve.user(user_id)
     client.users.delete(user_id)
     click.echo("User deleted.")
 
```

- [ ] **Step 5: Run the tests**

Run: `pytest -q tests/cli tests/test_redirects.py`
Expected: all pass

- [ ] **Step 6: Commit**

```bash
git add src/acmeeh_admin/cli tests/cli tests/test_redirects.py
git commit -m "Accept names instead of UUIDs in the CLI commands"
```

---

### Task 3: Names in filters

**Files:**
- Modify: `src/acmeeh_admin/cli/audit.py`, `src/acmeeh_admin/cli/certificates.py`
- Test: `tests/cli/test_resolve_filters.py`

**Interfaces:**
- Consumes: `client.resolve.user`, `client.resolve.account` (Task 1); the `named` fixture (Task 2).
- Produces: nothing used later.

- [ ] **Step 1: Write the failing test** in `tests/cli/test_resolve_filters.py`

```python
"""Filters accept names and send the matching IDs."""

from __future__ import annotations

from acmeeh_admin import AcmeehLookupError

FILTER = '{"account_id": "web", "domain": "a.lu"}'


def test_audit_user_filter(invoke, named):
    named.audit.list_page.return_value = ([], None)
    named.audit.export.return_value = []
    assert invoke("audit", "list", "--user-id", "dupont").exit_code == 0
    assert named.audit.list_page.call_args.kwargs["user_id"] == "user-id"
    assert invoke("audit", "export", "--user-id", "dupont").exit_code == 0
    assert named.audit.export.call_args.kwargs["user_id"] == "user-id"


def test_certificates_account_filter(invoke, named):
    named.certificates.search.return_value = []
    result = invoke("certificates", "search", "--account-id", "web")
    assert result.exit_code == 0
    assert named.certificates.search.call_args.kwargs["account_id"] == "account-id"


def test_filters_left_out_are_not_resolved(invoke, named):
    named.audit.list_page.return_value = ([], None)
    named.certificates.search.return_value = []
    invoke("audit", "list")
    invoke("certificates", "search")
    named.resolve.user.assert_not_called()
    named.resolve.account.assert_not_called()


def test_bulk_revoke_uses_the_same_id_for_preview_and_revocation(invoke, named):
    named.certificates.bulk_revoke.side_effect = [
        {"matching_certificates": 1},
        {"revoked": 1, "total_matched": 1, "errors": []},
    ]
    result = invoke("certificates", "bulk-revoke", FILTER, "--yes")
    assert result.exit_code == 0
    filters = [c.args[0] for c in named.certificates.bulk_revoke.call_args_list]
    assert filters == [{"account_id": "account-id", "domain": "a.lu"}] * 2


def test_bulk_revoke_stops_when_the_account_is_ambiguous(invoke, named):
    named.resolve.account.side_effect = AcmeehLookupError("Several ACME accounts")
    result = invoke("certificates", "bulk-revoke", FILTER, "--yes")
    assert result.exit_code == 1
    assert "Error: Several ACME accounts" in result.output
    named.certificates.bulk_revoke.assert_not_called()
```

- [ ] **Step 2: Run it to see it fail**

Run: `pytest -q tests/cli/test_resolve_filters.py`
Expected: FAIL, except `test_filters_left_out_are_not_resolved`

- [ ] **Step 3: Resolve the filters**

In `bulk-revoke`, the account is resolved once, before the preview, so that the preview and the revocation target the same account. A value that is not a string is left for the server to refuse.

```diff
diff --git a/src/acmeeh_admin/cli/audit.py b/src/acmeeh_admin/cli/audit.py
index 5e7eda1..ab423f0 100644
--- a/src/acmeeh_admin/cli/audit.py
+++ b/src/acmeeh_admin/cli/audit.py
@@ -21,7 +21,7 @@ def audit():
 @click.option("--limit", type=int, default=None, help="Page size")
 @click.option("--cursor", default=None, help="Pagination cursor")
 @click.option("--action", default=None, help="Filter by action")
-@click.option("--user-id", default=None, help="Filter by user ID")
+@click.option("--user-id", default=None, help="Filter by username or user ID")
 @click.option("--since", default=None, help="Filter: entries after this timestamp")
 @click.option("--until", default=None, help="Filter: entries before this timestamp")
 @click.option("--all", "fetch_all", is_flag=True, help="Fetch every page")
@@ -40,6 +40,8 @@ def list_audit(
     fetch_all: bool,
 ):
     """List audit log entries (single page, or every page with --all)."""
+    if user_id is not None:
+        user_id = client.resolve.user(user_id)
     filters = {"action": action, "user_id": user_id, "since": since, "until": until}
     if fetch_all:
         if cursor is not None:
@@ -75,7 +77,7 @@ def list_audit(
 
 @audit.command()
 @click.option("--action", default=None, help="Filter by action")
-@click.option("--user-id", default=None, help="Filter by user ID")
+@click.option("--user-id", default=None, help="Filter by username or user ID")
 @click.option("--since", default=None, help="Filter: entries after this timestamp")
 @click.option("--until", default=None, help="Filter: entries before this timestamp")
 @click.option("--output-file", "-o", default=None, help="Write NDJSON to file")
@@ -92,6 +94,9 @@ def export(
     """Export audit log as NDJSON (one JSON entry per line, whatever --format is)."""
     import json
 
+    if user_id is not None:
+        user_id = client.resolve.user(user_id)
+
     with warnings.catch_warnings(record=True) as caught:
         warnings.simplefilter("always")
         entries = client.audit.export(
diff --git a/src/acmeeh_admin/cli/certificates.py b/src/acmeeh_admin/cli/certificates.py
index 1960e06..7705479 100644
--- a/src/acmeeh_admin/cli/certificates.py
+++ b/src/acmeeh_admin/cli/certificates.py
@@ -30,7 +30,11 @@ def certificates():
     default=None,
     help="Filter by status",
 )
-@click.option("--account-id", default=None, help="Filter by account ID")
+@click.option(
+    "--account-id",
+    default=None,
+    help="Filter by account ID, thumbprint or EAB kid",
+)
 @click.option("--serial", default=None, help="Filter by serial number")
 @click.option("--fingerprint", default=None, help="Filter by SHA-256 fingerprint (hex)")
 @click.option("--expiring-before", default=None, help="Filter by expiry date")
@@ -56,6 +60,8 @@ def search(
     fetch_all: bool,
 ):
     """Search certificates with filters."""
+    if account_id is not None:
+        account_id = client.resolve.account(account_id)
     filters: dict[str, Any] = {
         "domain": domain,
         "status": status,
@@ -129,6 +135,10 @@ def bulk_revoke(
             '\'{"domain": "example.com"}\''
         )
 
+    account = filter_json.get("account_id")
+    if isinstance(account, str):
+        filter_json = {**filter_json, "account_id": client.resolve.account(account)}
+
     preview = client.certificates.bulk_revoke(filter_json, reason=reason, dry_run=True)
     if dry_run:
         output(preview, get_format(ctx))
```

- [ ] **Step 4: Run the tests**

Run: `pytest -q tests/cli`
Expected: all pass

- [ ] **Step 5: Commit**

```bash
git add src/acmeeh_admin/cli/audit.py src/acmeeh_admin/cli/certificates.py tests/cli/test_resolve_filters.py
git commit -m "Accept names in the audit and certificate filters"
```

---

### Task 4: Documentation and final checks

**Files:**
- Modify: `README.md`

**Interfaces:**
- Consumes: the behaviour of Tasks 1 to 3.
- Produces: nothing used later.

- [ ] **Step 1: Update `README.md`**

This diff includes the two lines already added in Task 1: skip them.

```diff
diff --git a/README.md b/README.md
index 308f8cb..1190d6f 100644
--- a/README.md
+++ b/README.md
@@ -35,6 +35,7 @@ Python client library and CLI for the **[ACMEEH](https://github.com/miichoow/ACM
   - [Global Options](#global-options)
   - [Configuration](#configuration)
   - [Authentication (CLI)](#authentication-1)
+  - [Names Instead of IDs](#names-instead-of-ids)
   - [Command Reference](#command-reference)
   - [Output Formats](#output-formats)
   - [CLI Output Messages](#cli-output-messages)
@@ -79,6 +80,7 @@ pip install -e ".[dev]"
 |------------|--------------|---------------|
 | `requests` | >= 2.28, < 3 | HTTP client   |
 | `click`    | >= 8.1, < 9  | CLI framework |
+| `idna`     | >= 2.5, < 4  | Domain names  |
 
 ---
 
@@ -95,6 +97,7 @@ from acmeeh_admin import (
     AcmeehAuthenticationError,  # 401/403 errors
     AcmeehConnectionError,      # Unreachable server / timeout
     AcmeehInvalidArgumentError, # Argument that cannot be sent (a ValueError)
+    AcmeehLookupError,          # Name that matches no object, or several
     AcmeehExportTruncatedWarning,  # Warning: the server cut an audit export
     __version__,                # Package version string (e.g. "1.1.0")
 )
@@ -256,6 +259,24 @@ The client exposes the following resource objects, each mapping to a group of Ad
 | `get_status() -> dict`        | Get current maintenance mode status.                   |
 | `set_status(enabled) -> dict` | Enable (`True`) or disable (`False`) maintenance mode. |
 
+#### `client.resolve` — Names to IDs
+
+The resource methods take the server's UUIDs. `client.resolve` finds them from unique names, by exact match:
+
+| Method                     | Accepts                                                     |
+|----------------------------|-------------------------------------------------------------|
+| `eab(value) -> str`        | kid                                                         |
+| `identifier(value) -> str` | Domain or IP address, optionally after `dns:` or `ip:`      |
+| `profile(value) -> str`    | CSR profile name                                            |
+| `user(value) -> str`       | Username                                                    |
+| `account(value) -> str`    | JWK thumbprint, or the kid of an EAB used by one account only |
+
+```python
+client.eab.revoke(client.resolve.eab("web-prod-01"))
+```
+
+A UUID is returned unchanged, without a request. `AcmeehLookupError` (an `AcmeehInvalidArgumentError`) is raised when nothing, or more than one object, matches.
+
 ### Error Handling
 
 All API errors raise typed exceptions (a successful response whose body is not JSON, for example a proxy's sign-in page, raises `AcmeehAdminError` too):
@@ -422,6 +443,28 @@ acmeeh-admin logout
 acmeeh-admin --server https://acme.internal --token <TOKEN> users list
 ```
 
+### Names Instead of IDs
+
+Wherever a command takes one of these, give the UUID or a unique name:
+
+| Placeholder    | Also accepts                                                                      |
+|----------------|-----------------------------------------------------------------------------------|
+| `<EAB>`        | kid                                                                               |
+| `<IDENTIFIER>` | Domain or IP address (`example.com`, `10.0.0.1`), optionally after `dns:` or `ip:` |
+| `<PROFILE>`    | CSR profile name                                                                  |
+| `<USER>`       | Username                                                                          |
+| `<ACCOUNT>`    | JWK thumbprint, or the kid of its EAB                                             |
+
+```bash
+acmeeh-admin eab add-identifier web-prod-01 example.com
+acmeeh-admin eab assign-profile web-prod-01 web-server
+```
+
+- Names match exactly. When nothing or several objects match, the command changes nothing and exits with code 1.
+- One EAB credential can create several accounts: its kid is accepted as `<ACCOUNT>` only when it has created one, whatever its status. Otherwise the error lists the account IDs.
+- A value in UUID form is always taken as an ID, even if a kid has that form.
+- Finding an account by thumbprint reads the whole account list.
+
 ### Command Reference
 
 #### `users` — Admin User Management
@@ -430,12 +473,12 @@ acmeeh-admin --server https://acme.internal --token <TOKEN> users list
 acmeeh-admin users list                          # List all admin users
 acmeeh-admin users create <USERNAME> <EMAIL>     # Create user (default role: auditor)
 acmeeh-admin users create <USERNAME> <EMAIL> --role admin
-acmeeh-admin users get <USER_ID>                 # Get user details
-acmeeh-admin users update <USER_ID> --role admin # Update user role
-acmeeh-admin users update <USER_ID> --enabled    # Enable user
-acmeeh-admin users update <USER_ID> --disabled   # Disable user
-acmeeh-admin users delete <USER_ID>              # Delete user (with confirmation)
-acmeeh-admin users delete <USER_ID> --yes        # Delete without confirmation (scripting)
+acmeeh-admin users get <USER>                 # Get user details
+acmeeh-admin users update <USER> --role admin # Update user role
+acmeeh-admin users update <USER> --enabled    # Enable user
+acmeeh-admin users update <USER> --disabled   # Disable user
+acmeeh-admin users delete <USER>              # Delete user (with confirmation)
+acmeeh-admin users delete <USER> --yes        # Delete without confirmation (scripting)
 acmeeh-admin users me                            # Current user's profile
 acmeeh-admin users reset-password                # Reset current user's password (invalidates all your tokens: log in again)
 ```
@@ -451,8 +494,8 @@ acmeeh-admin accounts list --created-after 2026-01-01       # Created on/after d
 acmeeh-admin accounts list --created-before 2026-04-01      # Created before date
 acmeeh-admin accounts list --limit 50 --offset 0            # Paginate results
 acmeeh-admin accounts list --all                           # Every page
-acmeeh-admin accounts get <ACCOUNT_ID>                      # Get a single account
-acmeeh-admin accounts revoke <ACCOUNT_ID> --reason "retired host"  # Revoke (with confirmation, or --yes)
+acmeeh-admin accounts get <ACCOUNT>                      # Get a single account
+acmeeh-admin accounts revoke <ACCOUNT> --reason "retired host"  # Revoke (with confirmation, or --yes)
 ```
 
 #### `audit` — Audit Log
@@ -460,12 +503,12 @@ acmeeh-admin accounts revoke <ACCOUNT_ID> --reason "retired host"  # Revoke (wit
 ```bash
 acmeeh-admin audit list                                     # List recent audit entries
 acmeeh-admin audit list --action login --since 2024-01-01   # Filter by action and date
-acmeeh-admin audit list --user-id <ID> --limit 50           # Filter by user with page size
+acmeeh-admin audit list --user-id <USER> --limit 50           # Filter by user with page size
 acmeeh-admin audit list --until 2024-06-01 --cursor <TOKEN> # Next page (the cursor is printed on stderr when more entries exist)
 acmeeh-admin audit list --all --limit 200                  # Every page
 acmeeh-admin audit export                                                      # Export as NDJSON on stdout, whatever --format is (the server caps it)
 acmeeh-admin audit export --action bulk_revoke                                 # Export filtered by action
-acmeeh-admin audit export --user-id <ID>                                       # Export filtered by user
+acmeeh-admin audit export --user-id <USER>                                       # Export filtered by user
 acmeeh-admin audit export --since 2024-01-01 --until 2024-02-01               # Export date range
 acmeeh-admin audit export -o audit.json                                        # Write NDJSON to file
 acmeeh-admin audit export --since 2024-01-01 --until 2024-02-01 -o audit.json  # Export date range to file
@@ -478,16 +521,16 @@ acmeeh-admin eab list                                        # List all EAB cred
 acmeeh-admin eab create <KID>                                # Create EAB credential
 acmeeh-admin eab create <KID> --label "prod-01"              # Create with label
 acmeeh-admin eab create <KID> --max-accounts 3 -d "INC-1234"  # Limit the accounts, record a ticket
-acmeeh-admin eab get <CRED_ID>                               # Get credential details
-acmeeh-admin eab set-policy <CRED_ID> --max-accounts 6       # Change the limit (N, unlimited, default)
-acmeeh-admin eab rotate-hmac <CRED_ID> -d "INC-1240: leaked"  # New HMAC key, same kid and accounts
-acmeeh-admin eab revoke <CRED_ID>                            # Revoke credential
-acmeeh-admin eab add-identifier <EAB_ID> <IDENTIFIER_ID>     # Link an allowed identifier
-acmeeh-admin eab remove-identifier <EAB_ID> <IDENTIFIER_ID>  # Unlink an allowed identifier
-acmeeh-admin eab list-identifiers <EAB_ID>                   # List linked identifiers
-acmeeh-admin eab assign-profile <EAB_ID> <PROFILE_ID>        # Assign a CSR profile
-acmeeh-admin eab unassign-profile <EAB_ID>                   # Remove CSR profile assignment (auto-resolves profile ID)
-acmeeh-admin eab get-profile <EAB_ID>                        # Get assigned CSR profile
+acmeeh-admin eab get <EAB>                               # Get credential details
+acmeeh-admin eab set-policy <EAB> --max-accounts 6       # Change the limit (N, unlimited, default)
+acmeeh-admin eab rotate-hmac <EAB> -d "INC-1240: leaked"  # New HMAC key, same kid and accounts
+acmeeh-admin eab revoke <EAB>                            # Revoke credential
+acmeeh-admin eab add-identifier <EAB> <IDENTIFIER>     # Link an allowed identifier
+acmeeh-admin eab remove-identifier <EAB> <IDENTIFIER>  # Unlink an allowed identifier
+acmeeh-admin eab list-identifiers <EAB>                   # List linked identifiers
+acmeeh-admin eab assign-profile <EAB> <PROFILE>        # Assign a CSR profile
+acmeeh-admin eab unassign-profile <EAB>                   # Remove CSR profile assignment (auto-resolves profile ID)
+acmeeh-admin eab get-profile <EAB>                        # Get assigned CSR profile
 ```
 
 In `eab list`, `ACCOUNTS` shows active/created accounts. The limit applies to created accounts, revoked ones included.
@@ -502,12 +545,12 @@ In `eab list`, `ACCOUNTS` shows active/created accounts. The limit applies to cr
 acmeeh-admin identifiers list                              # List all allowed identifiers
 acmeeh-admin identifiers create dns "*.example.com"        # Allow a DNS identifier
 acmeeh-admin identifiers create ip 10.0.0.1                # Allow an IP identifier
-acmeeh-admin identifiers get <ID>                          # Get identifier details
-acmeeh-admin identifiers delete <ID>                       # Delete (with confirmation)
-acmeeh-admin identifiers delete <ID> --yes                 # Delete without confirmation (scripting)
-acmeeh-admin identifiers add-account <ID> <ACCOUNT_ID>     # Link to ACME account
-acmeeh-admin identifiers remove-account <ID> <ACCOUNT_ID>  # Unlink from account
-acmeeh-admin identifiers list-for-account <ACCOUNT_ID>     # List identifiers for account
+acmeeh-admin identifiers get <IDENTIFIER>                          # Get identifier details
+acmeeh-admin identifiers delete <IDENTIFIER>                       # Delete (with confirmation)
+acmeeh-admin identifiers delete <IDENTIFIER> --yes                 # Delete without confirmation (scripting)
+acmeeh-admin identifiers add-account <IDENTIFIER> <ACCOUNT>     # Link to ACME account
+acmeeh-admin identifiers remove-account <IDENTIFIER> <ACCOUNT>  # Unlink from account
+acmeeh-admin identifiers list-for-account <ACCOUNT>     # List identifiers for account
 ```
 
 #### `profiles` — CSR Profile Management
@@ -516,15 +559,15 @@ acmeeh-admin identifiers list-for-account <ACCOUNT_ID>     # List identifiers fo
 acmeeh-admin profiles list                                       # List all profiles
 acmeeh-admin profiles create "web-server" '{"authorized_keys":{"RSA":2048}}'   # Create profile
 acmeeh-admin profiles create "web-server" '{"authorized_keys":{"RSA":2048}}' --description "Web servers"
-acmeeh-admin profiles get <PROFILE_ID>                           # Get profile details
-acmeeh-admin profiles update <ID> "new-name" '{"authorized_keys":{"EC.secp256r1":256}}'                     # Full replacement (keeps the current description)
-acmeeh-admin profiles update <ID> "new-name" '{"authorized_keys":{"EC.secp256r1":256}}' --description "EC profile"
-acmeeh-admin profiles delete <PROFILE_ID>                        # Delete (with confirmation)
-acmeeh-admin profiles delete <PROFILE_ID> --yes                  # Delete without confirmation (scripting)
-acmeeh-admin profiles validate <PROFILE_ID> <CSR_BASE64>         # Dry-run CSR validation
-acmeeh-admin profiles assign-account <PROFILE_ID> <ACCOUNT_ID>   # Assign to account
-acmeeh-admin profiles unassign-account <PROFILE_ID> <ACCOUNT_ID> # Unassign from account
-acmeeh-admin profiles get-for-account <ACCOUNT_ID>               # Get account's profile
+acmeeh-admin profiles get <PROFILE>                           # Get profile details
+acmeeh-admin profiles update <PROFILE> "new-name" '{"authorized_keys":{"EC.secp256r1":256}}'                     # Full replacement (keeps the current description)
+acmeeh-admin profiles update <PROFILE> "new-name" '{"authorized_keys":{"EC.secp256r1":256}}' --description "EC profile"
+acmeeh-admin profiles delete <PROFILE>                        # Delete (with confirmation)
+acmeeh-admin profiles delete <PROFILE> --yes                  # Delete without confirmation (scripting)
+acmeeh-admin profiles validate <PROFILE> <CSR_BASE64>         # Dry-run CSR validation
+acmeeh-admin profiles assign-account <PROFILE> <ACCOUNT>   # Assign to account
+acmeeh-admin profiles unassign-account <PROFILE> <ACCOUNT> # Unassign from account
+acmeeh-admin profiles get-for-account <ACCOUNT>               # Get account's profile
 ```
 
 #### `certificates` — Certificate Operations
@@ -534,7 +577,7 @@ acmeeh-admin certificates search                                   # List all ce
 acmeeh-admin certificates search --domain example.com              # Filter by domain
 acmeeh-admin certificates search --status active --limit 10        # Filter by status
 acmeeh-admin certificates search --expiring-before 2024-12-31      # Expiring soon
-acmeeh-admin certificates search --account-id <ACCT_ID>            # Filter by account
+acmeeh-admin certificates search --account-id <ACCOUNT>            # Filter by account
 acmeeh-admin certificates search --serial <SERIAL>                 # Filter by serial
 acmeeh-admin certificates search --limit 20 --offset 40            # Paginate results
 acmeeh-admin certificates search --fingerprint <SHA256_HEX>       # Filter by fingerprint
```

- [ ] **Step 2: Run every check** (in Git Bash; the two test halves run in parallel)

```bash
ruff check src/ tests/ && ruff format --check src/ tests/ && mypy
pytest -q tests/cli & pytest -q tests --ignore=tests/cli & wait
```

Expected: lint, format and types clean; 313 tests pass and 2 are skipped in `tests/cli`; 259 pass in the rest.

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "Document names instead of UUIDs"
```

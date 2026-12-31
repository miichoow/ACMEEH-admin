# acmeeh-admin

[![Tests](https://github.com/miichoow/ACMEEH-admin/actions/workflows/test.yml/badge.svg)](https://github.com/miichoow/ACMEEH-admin/actions/workflows/test.yml)
[![PyPI version](https://img.shields.io/pypi/v/acmeeh-admin)](https://pypi.org/project/acmeeh-admin/)
[![Python versions](https://img.shields.io/pypi/pyversions/acmeeh-admin)](https://pypi.org/project/acmeeh-admin/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/miichoow/ACMEEH-admin/blob/main/LICENSE)
[![codecov](https://codecov.io/gh/miichoow/ACMEEH-admin/branch/main/graph/badge.svg)](https://codecov.io/gh/miichoow/ACMEEH-admin)
[![Code Style](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

Python client library and CLI for the **[ACMEEH](https://github.com/miichoow/ACMEEH) Admin API**.

[ACMEEH](https://github.com/miichoow/ACMEEH) is a production-ready ACME server (RFC 8555) for internal PKI management, supporting pluggable CA backends, HTTP-01/DNS-01/TLS-ALPN-01 challenges, EAB, CSR profiles, CRL generation, and certificate lifecycle hooks. This package provides both a **Python client** and a **CLI** for its token-authenticated Admin REST API.

- **Library**: Programmatic access via `AcmeehAdminClient`
- **CLI**: `acmeeh-admin` command-line tool for operators and scripts

## Table of Contents

- [Requirements](#requirements)
- [Installation](#installation)
- [Dependencies](#dependencies)
- [Python Library](#python-library)
  - [Public API](#public-api)
  - [Quick Start](#quick-start)
  - [Constructor](#constructor)
  - [Authentication](#authentication)
  - [Resource Reference](#resource-reference)
  - [Error Handling](#error-handling)
  - [Pagination](#pagination)
  - [Thread Safety](#thread-safety)
  - [Synchronous Only](#synchronous-only)
  - [Connection Pooling and Proxies](#connection-pooling-and-proxies)
  - [Retries](#retries)
- [CLI](#cli)
  - [Global Options](#global-options)
  - [Configuration](#configuration)
  - [Authentication (CLI)](#authentication-1)
  - [Names Instead of IDs](#names-instead-of-ids)
  - [Command Reference](#command-reference)
  - [Output Formats](#output-formats)
  - [CLI Output Messages](#cli-output-messages)
  - [Exit Codes](#exit-codes)
  - [CLI Examples](#cli-examples)
- [REST API Endpoints](#rest-api-endpoints)
- [Architecture](#architecture)
- [Testing](#testing)
- [Security Considerations](#security-considerations)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

## Requirements

- Python 3.10+
- A running [ACMEEH](https://github.com/miichoow/ACMEEH) server with the admin module enabled

## Installation

```bash
pip install acmeeh-admin
```

Or install from source:

```bash
git clone <repo-url>
cd acmeeh-admin
pip install .
```

For development (includes pytest and responses):

```bash
pip install -e ".[dev]"
```

## Dependencies

| Package    | Version      | Purpose       |
|------------|--------------|---------------|
| `requests` | >= 2.28, < 3 | HTTP client   |
| `click`    | >= 8.1, < 9  | CLI framework |
| `idna`     | >= 2.5, < 4  | Domain names  |

---

## Python Library

### Public API

The package exports the following symbols from `acmeeh_admin`:

```python
from acmeeh_admin import (
    AcmeehAdminClient,          # Main client class
    AcmeehAdminError,           # Base exception for HTTP 4xx/5xx
    AcmeehAuthenticationError,  # 401/403 errors
    AcmeehConnectionError,      # Unreachable server / timeout
    AcmeehInvalidArgumentError, # Argument that cannot be sent (a ValueError)
    AcmeehLookupError,          # Name that matches no object, or several
    AcmeehExportTruncatedWarning,  # Warning: the server cut an audit export
    __version__,                # Package version string (e.g. "1.4.1")
)
```

### Quick Start

```python
from acmeeh_admin import AcmeehAdminClient

# Authenticate with an existing token
client = AcmeehAdminClient("https://acme.internal", token="your-bearer-token")

# Or authenticate interactively
client = AcmeehAdminClient("https://acme.internal")
client.login("admin", "password")

# Use the API
users = client.users.list()
cert = client.certificates.get_by_serial("1a2b3c")

# Clean up
client.logout()
```

### Constructor

```python
AcmeehAdminClient(
    base_url: str,
    *,
    token: str | None = None,      # Bearer token for authentication
    verify_ssl: bool = True,        # Set False for self-signed certs
    timeout: int = 30,              # Request timeout in seconds
    api_prefix: str = "/api",       # Admin API path prefix
)
```

`ca.test_sign()`, `notifications.retry()` and `notifications.retry_one()` wait at least 120 seconds for the answer, because the server itself waits for the CA or the mail server.

### Authentication

| Method                             | Description                                                                                                   |
|------------------------------------|---------------------------------------------------------------------------------------------------------------|
| `client.login(username, password)` | Authenticate and store the token for subsequent requests. Returns the login response dict (includes `token`). |
| `client.logout()`                  | Revoke the current token and clear it from the session. Returns the server response dict.                     |
| `client.token`                     | Property to get/set the bearer token directly.                                                                |

### Resource Reference

The client exposes the following resource objects, each mapping to a group of Admin API endpoints.

#### `client.users` — Admin User Management

| Method                                            | Description                                                            |
|---------------------------------------------------|------------------------------------------------------------------------|
| `list(*, limit, offset) -> list[dict]` | List admin users. |
| `list_all(*, limit) -> list[dict]` | Fetch every page of admin users (`limit` sets the page size). |
| `create(username, email, role="auditor") -> dict` | Create a new admin user. Response includes the generated password.     |
| `get(user_id) -> dict`                            | Get a specific admin user by ID.                                       |
| `update(user_id, **kwargs) -> dict` | Update an admin user. Accepts `enabled` (bool), `role` (str) and `email` (str). `email` needs ACMEEH 2.6.0 or newer: an older server ignores it and returns the user unchanged. |
| `delete(user_id) -> None`                         | Delete an admin user.                                                  |
| `revoke_sessions(user_id) -> dict` | Invalidate every token of a user, who stays enabled and keeps the same password. Needs ACMEEH 2.5.0 or newer. |
| `me() -> dict`                                    | Get the current (authenticated) user's profile.                        |
| `reset_password(user_id=None) -> dict` | Reset a password and return the user with the new one. Without `user_id`, it is your own. Resetting another user's needs ACMEEH 2.6.0 or newer. |

#### `client.lockouts` (Login Lockouts)

| Method | Description |
|--------|-------------|
| `list(*, limit, offset) -> list[dict]` | List the admin logins blocked after too many failures: `key` and `remaining_seconds`. |
| `list_all(*, limit) -> list[dict]` | Fetch every page of lockouts (`limit` sets the page size). |
| `clear(key) -> None` | Lift a lockout before it runs out. `key` is `<IP address>:<username>`, as listed. |

> Needs ACMEEH 2.5.0 or newer.

#### `client.accounts` — ACME Accounts

| Method                                                                                                                              | Description                                                                                                            |
|-------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------|
| `list(*, status, eab_only, eab_kid, contact, created_before, created_after, limit, offset) -> list[dict]`                           | List ACME accounts with optional filters. `status` is one of `valid`, `deactivated`, `revoked`. Dates are ISO 8601.    |
| `list_all(*, status, eab_only, eab_kid, contact, created_before, created_after, limit) -> list[dict]` | Fetch every page of accounts (`limit` sets the page size). |
| `get(account_id) -> dict`                                                                                                           | Get a single ACME account by ID, including contacts, EAB kid, and assigned CSR profile (if any).                       |
| `list_authorizations(account_id, *, status, limit, offset) -> list[dict]` | List one page of the authorizations of an account. Needs ACMEEH 2.6.0 or newer. |
| `list_all_authorizations(account_id, *, status, limit) -> list[dict]` | Fetch every page of them (`limit` sets the page size). |
| `check_identifier(account_id, value, *, type=None) -> dict` | Tell whether an account may order a name: `allowed` (bool) and `problems`, each with a `rule` and a `detail`. Needs ACMEEH 2.6.0 or newer. |
| `set_contacts(account_id, contacts, *, description=None) -> dict` | Replace every contact, for example with `["mailto:ops@example.com"]`. An empty list removes them, unless the server requires one. Needs ACMEEH 2.6.0 or newer. |
| `revoke(account_id, *, reason=None, description=None) -> dict` | Revoke an account. Its certificates stay valid. |

> Auditor-role tokens receive a redacted view (no full JWK, only the thumbprint).

#### `client.orders` (ACME Orders)

| Method | Description |
|--------|-------------|
| `list(*, status, account_id, domain, created_before, created_after, limit, offset) -> list[dict]` | List ACME orders, newest first. `status` is one of `pending`, `ready`, `processing`, `valid`, `invalid`. `domain` matches one identifier of the order exactly. Dates are ISO 8601. |
| `list_all(*, status, account_id, domain, created_before, created_after, limit) -> list[dict]` | Fetch every page of orders (`limit` sets the page size). |
| `get(order_id) -> dict` | Get one order with its `authorizations`, their `challenges` and the `error` of each failed validation. |
| `cancel(order_id, *, description=None) -> dict` | Cancel a `pending` or `ready` order. The account can still place others. Needs ACMEEH 2.6.0 or newer. |

> Needs ACMEEH 2.5.0 or newer.

#### `client.authorizations` (ACME Authorizations)

| Method | Description |
|--------|-------------|
| `deactivate(authorization_id, *, description=None) -> dict` | Deactivate a `pending` or `valid` authorization, so that the account has to prove control of the name again. Certificates already issued stay valid. |

> Needs ACMEEH 2.6.0 or newer.

#### `client.audit` — Audit Log

| Method                                                                | Description                                                                    |
|-----------------------------------------------------------------------|--------------------------------------------------------------------------------|
| `list(*, limit, cursor, action, user_id, since, until) -> list[dict]` | Fetch a single page of audit log entries. All parameters are optional filters. |
| `list_page(*, limit, cursor, action, user_id, since, until) -> tuple[list[dict], str \| None]` | Like `list()`, but also returns the cursor of the next page (`None` on the last page). Pass it back as `cursor`. |
| `list_all(*, limit, **filters) -> list[dict]`                         | Fetch all pages and return a flat list. Accepts the same filters as `list()` except `cursor`. |
| `export(*, action, user_id, since, until) -> list[dict]`              | Export audit log as parsed NDJSON entries (streamed). The server caps an export (`max_page_size` x 10 entries, newest first); when it cuts one **and the server reports it** with the `X-Export-Truncated` header (ACMEEH v2.4.1 and earlier do not send it, so a cut export goes unnoticed there), an `AcmeehExportTruncatedWarning` is issued: narrow the filters (e.g. `since`/`until`) or use `list_all()` to get the rest. |
| `nonces(*, nonce, client_ip, since, until, limit, offset) -> list[dict]` | List one page of the nonces that ACME clients have used, newest first. Empty unless the server has `nonce.audit_consumed` on. Needs ACMEEH 2.6.1 or newer. |
| `nonces_all(*, nonce, client_ip, since, until, limit) -> list[dict]` | Fetch every page of `nonces()` (`limit` sets the page size). |

#### `client.eab` — External Account Binding (EAB) Credentials

| Method                                                  | Description                                                         |
|---------------------------------------------------------|---------------------------------------------------------------------|
| `list(*, kid, label, revoked, limit, offset) -> list[dict]` | List the EAB credentials. `kid` matches exactly, `label` matches a part in any case, `revoked` is a bool. |
| `list_all(*, kid, label, revoked, limit) -> list[dict]` | Fetch every page of EAB credentials (`limit` sets the page size). |
| `create(kid, label="", *, max_accounts=None, description=None) -> dict` | Create an EAB credential. Response includes the generated HMAC key. `max_accounts` is a number or `"unlimited"`. |
| `get(cred_id) -> dict`                                  | Get a specific EAB credential by ID.                                |
| `revoke(cred_id, *, description=None) -> dict` | Revoke an EAB credential and every account created with it. |
| `rotate_hmac(cred_id, *, description=None) -> dict` | Replace the HMAC key, shown only in this response. The kid and existing accounts do not change. |
| `set_max_accounts(cred_id, max_accounts, *, description=None) -> dict` | Set the account limit: a number, `"unlimited"`, or `None` for the server default. Never revokes an account. |
| `set_label(cred_id, label, *, description=None) -> dict` | Change the label; an empty one removes it. Needs ACMEEH 2.5.0 or newer. |
| `add_identifier(eab_id, identifier_id, *, description=None) -> None` | Link an allowed identifier to a credential.                         |
| `remove_identifier(eab_id, identifier_id, *, description=None) -> None` | Unlink an allowed identifier from a credential.                     |
| `list_identifiers(eab_id, *, limit, offset) -> list[dict]` | List allowed identifiers linked to a credential. |
| `list_all_identifiers(eab_id, *, limit) -> list[dict]` | Fetch every page of them (`limit` sets the page size). |
| `assign_csr_profile(eab_id, profile_id) -> None`        | Assign a CSR profile to a credential.                               |
| `unassign_csr_profile(eab_id, profile_id) -> None`      | Remove the CSR profile assignment from a credential.                |
| `get_csr_profile(eab_id) -> dict \| None`               | Get the CSR profile assigned to a credential. Returns `None` if no profile is assigned. |

#### `client.identifiers` — Allowed Identifier Management

| Method                                              | Description                                                              |
|-----------------------------------------------------|--------------------------------------------------------------------------|
| `list(*, type, value, limit, offset) -> list[dict]` | List the allowed identifiers. `type` is `"dns"` or `"ip"`, `value` matches one domain or address exactly. |
| `list_all(*, type, value, limit) -> list[dict]` | Fetch every page of allowed identifiers (`limit` sets the page size). |
| `create(identifier_type, value, *, description=None) -> dict` | Create a new allowed identifier. `identifier_type` is `"dns"` or `"ip"`. |
| `get(identifier_id) -> dict`                        | Get an allowed identifier with its associated accounts.                  |
| `delete(identifier_id, *, description=None) -> None` | Delete an allowed identifier.                                            |
| `add_account(identifier_id, account_id, *, description=None) -> None` | Associate an identifier with an ACME account.                            |
| `remove_account(identifier_id, account_id, *, description=None) -> None` | Remove an identifier-account association.                                |
| `list_for_account(account_id, *, limit, offset) -> list[dict]` | List allowed identifiers for a specific ACME account. |
| `list_all_for_account(account_id, *, limit) -> list[dict]` | Fetch every page of them (`limit` sets the page size). |

#### `client.profiles` — CSR Profile Management

| Method                                                           | Description                                                          |
|------------------------------------------------------------------|----------------------------------------------------------------------|
| `list(*, limit, offset) -> list[dict]` | List CSR profiles. |
| `list_all(*, limit) -> list[dict]` | Fetch every page of CSR profiles (`limit` sets the page size). |
| `create(name, profile_data, description="") -> dict`             | Create a new CSR profile. `profile_data` is a dict of profile rules. |
| `get(profile_id) -> dict`                                        | Get a specific CSR profile with associated accounts.                 |
| `update(profile_id, name, profile_data, description="") -> dict` | Update a CSR profile (full replacement).                             |
| `delete(profile_id) -> None`                                     | Delete a CSR profile.                                                |
| `validate(profile_id, csr_b64) -> dict`                          | Dry-run validate a CSR against a profile. `csr_b64` is the DER CSR in **standard** base64 (not base64url). |
| `assign_account(profile_id, account_id) -> None`                 | Assign a CSR profile to an ACME account.                             |
| `unassign_account(profile_id, account_id) -> None`               | Remove a profile-account assignment.                                 |
| `get_for_account(account_id) -> dict \| None`                    | Get the CSR profile assigned to an ACME account. Returns `None` if no profile is assigned. |

#### `client.certificates` — Certificate Operations

| Method                                                    | Description                                                                                                                    |
|-----------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------|
| `search(**filters) -> list[dict]`                         | Search certificates. Filters: `account_id`, `serial`, `fingerprint`, `status`, `domain`, `eab_kid`, `public_key_fingerprint`, `expiring_before`, `issued_before`, `issued_after`, `limit`, `offset`. |
| `export(file, *, format="ndjson", **filters) -> None` | Write every matching certificate, without its PEM, to a file opened in binary mode, as `"ndjson"` or `"csv"`. Takes the filters of `search()` except `limit` and `offset`. Raises `AcmeehConnectionError` when the transfer is interrupted, or when fewer certificates arrive than the server announced; the file is then incomplete. Needs ACMEEH 2.6.0 or newer. |
| `get_by_serial(serial) -> dict`                           | Get a certificate by serial number.                                                                                            |
| `get_by_fingerprint(fingerprint) -> dict`                 | Get a certificate by SHA-256 fingerprint (hex).                                                                                |
| `get_by_id(certificate_id) -> dict` | Get a certificate by its ID, which is the `certificate_id` of an order. Needs ACMEEH 2.6.0 or newer. |
| `get_pem(serial) -> str` | Download the PEM chain that the ACME client received, leaf first. Needs ACMEEH 2.5.0 or newer. |
| `revoke(serial, *, reason=None, description=None) -> dict` | Revoke one certificate and return it. `reason` is an RFC 5280 revocation reason code. Needs ACMEEH 2.6.0 or newer. |
| `search_all(**filters) -> list[dict]`                     | Like `search()`, but follows `Link` headers and returns every page (`limit` sets the page size). |
| `bulk_revoke(filter, reason=None, dry_run=False, confirm_count=None) -> dict` | Revoke multiple certificates matching a filter. `filter` is a dict with keys such as `domain`, `account_id`, `serial_numbers`, etc. `reason` is an RFC 5280 revocation reason code (one of 0, 1, 2, 3, 4, 5, 9, 10; 4 = superseded). When more than 100 certificates match, the server answers `409` unless `confirm_count` repeats the matching count: run once with `dry_run=True` to get `matching_certificates`. One request stops after 15 seconds or 10,000 certificates: while `remaining` in the answer is not 0, call it again with that number as `confirm_count`. The CLI does so by itself. ACMEEH before 2.6.1 has no `remaining`. |
| `request_renewal(filter, *, dry_run=False, confirm_count=None, description=None) -> dict` | Ask the ACME clients to renew the matching certificates now, through ARI. The certificates stay valid. `filter`, `dry_run` and `confirm_count` work as in `bulk_revoke()`. Needs ACMEEH 2.6.0 or newer with ARI enabled. |

> **Note:** `certificates search --fingerprint <SHA256_HEX>` filters the listing; `certificates get-by-fingerprint <SHA256_HEX>` fetches a single certificate.
>
> The server matches serials and fingerprints **exactly**: pass the serial as `certificates search` shows it (no zero padding, no `0x` prefix, no colons) and the fingerprint as lowercase hex without colons.

> The filters `eab_kid`, `public_key_fingerprint`, `issued_before` and `issued_after` need ACMEEH 2.6.0 or newer. **An older server ignores them in a search and returns certificates that do not match.** In `bulk_revoke()` and `request_renewal()`, `eab_kid` needs ACMEEH 2.6.1 or newer; an older server refuses it there.

#### `client.notifications` — Notification Management

| Method                                         | Description                                                |
|------------------------------------------------|------------------------------------------------------------|
| `list(*, status, limit, offset) -> list[dict]` | List notifications with optional filters. All parameters are optional. |
| `list_all(*, status, limit) -> list[dict]`     | Fetch every page of notifications (`limit` sets the page size). |
| `retry() -> dict`                              | Retry all failed notifications. Returns `{"retried": count}`.         |
| `retry_one(notification_id) -> dict` | Send one failed notification again and return it: `status` is `sent`, or `failed` if it failed again. Needs ACMEEH 2.5.0 or newer. |
| `send_test() -> dict` | Send a test message to the address of the current user. Returns `{"recipient": address}`. Raises `AcmeehAdminError` with status 502 and the reason when the mail server refuses it. Needs ACMEEH 2.6.0 or newer. |
| `purge(days=30) -> dict`                       | Purge sent notifications older than `days` days. Returns `{"purged": count}`. |

#### `client.crl` — CRL Management

| Method              | Description                                 |
|---------------------|---------------------------------------------|
| `rebuild() -> dict` | Force a CRL rebuild. Returns health status. |
| `get_status() -> dict` | Get the health status without rebuilding. Needs ACMEEH 2.5.0 or newer. |

#### `client.maintenance` — Maintenance Mode

| Method                        | Description                                            |
|-------------------------------|--------------------------------------------------------|
| `get_status() -> dict`        | Get current maintenance mode status.                   |
| `set_status(enabled) -> dict` | Enable (`True`) or disable (`False`) maintenance mode. |

#### `client.ca` (Certificate Authority)

| Method | Description |
|--------|-------------|
| `test_sign() -> dict` | Have the CA sign a throwaway certificate, to check that issuance works. Raises `AcmeehAdminError` with status 502 when the CA fails. |
| `reset_circuit_breaker(*, description=None) -> dict` | Have every server process call the CA again without waiting for the recovery timeout. Returns the `previous_state` and `state` of the process that answers; the others follow within about 5 seconds. Needs ACMEEH 2.6.0 or newer. |

> Needs ACMEEH 2.5.0 or newer. Each call to `test_sign()` issues a real one-day certificate, which ACMEEH does not store and which may count against a quota of the CA.

#### `client.system` (Statistics and Server State)

| Method | Description |
|--------|-------------|
| `get_stats() -> dict` | Count the accounts, orders and certificates by state. |
| `get_timeseries(*, since=None, until=None) -> dict` | Count the orders and certificates of each day (UTC), under `days`. `since` and `until` are dates (`YYYY-MM-DD`), both included; the default is the last 30 days. Needs ACMEEH 2.6.0 or newer. |
| `get_config() -> dict` | Get the settings of the one server process that answers: `settings`, without the secrets, and `hidden`, the names of the settings left out. Needs ACMEEH 2.6.0 or newer. |
| `reload(*, description=None) -> dict` | Have every server process read its configuration file again. Returns the changes `applied` by the process that answers, and the sections under `restart_required`; the other processes follow within about 5 seconds. Raises `AcmeehAdminError` with status 409 when the file is not valid. Needs ACMEEH 2.6.0 or newer. |
| `get_status() -> dict` | Get the version and the state of the CA circuit breaker, database pool, workers and hooks (`hooks` needs ACMEEH 2.6.0 or newer). Describes the one server process that answers, named by `hostname` and `pid`. |

> Needs ACMEEH 2.5.0 or newer.

#### `client.resolve` — Names to IDs

The resource methods take the server's UUIDs. `client.resolve` finds them from unique names, by exact match:

| Method                     | Accepts                                                     |
|----------------------------|-------------------------------------------------------------|
| `eab(value) -> str`        | kid                                                         |
| `identifier(value) -> str` | Domain or IP address, optionally after `dns:` or `ip:`      |
| `profile(value) -> str`    | CSR profile name                                            |
| `user(value) -> str`       | Username                                                    |
| `account(value) -> str`    | JWK thumbprint, or the kid of an EAB used by one account only |

```python
client.eab.revoke(client.resolve.eab("web-prod-01"))
```

A UUID is returned unchanged, without a request. `AcmeehLookupError` (an `AcmeehInvalidArgumentError`) is raised when nothing, or more than one object, matches.

### Error Handling

All API errors raise typed exceptions (a successful response whose body is not JSON, for example a proxy's sign-in page, raises `AcmeehAdminError` too):

```python
from acmeeh_admin import (
    AcmeehAdminError,            # Base: any HTTP 4xx/5xx
    AcmeehAuthenticationError,   # 401 Unauthorized / 403 Forbidden
    AcmeehConnectionError,       # Server unreachable / timeout
)

try:
    client.users.get("nonexistent-id")
except AcmeehAuthenticationError as e:
    print(f"Auth failed: {e.detail}")  # Human-readable message
except AcmeehAdminError as e:
    print(f"[{e.status_code}] {e.detail}")
    print(f"RFC 7807 type: {e.error_type}")
    print(f"Raw response: {e.response}")
```

A redirect (301, 302 or 303) that would turn a write request into a `GET` is refused with an `AcmeehAdminError` that names the new address, because the operation would not be carried out: use the final address (for example `https://` instead of `http://`) as the server URL. 307 and 308 redirects are followed.

Identifiers, serials and fingerprints passed to the methods are percent-encoded into a single URL path segment, so they can never change which endpoint is called. An empty value, `.` or `..` cannot be used as a path segment: the library raises `AcmeehInvalidArgumentError` (a `ValueError`) before sending anything, and the CLI prints it as an error and exits with code 1.

Error attributes:

| Attribute     | Type                        | Description                                |
|---------------|-----------------------------|--------------------------------------------|
| `status_code` | `int`                       | HTTP status code (0 for connection errors) |
| `detail`      | `str`                       | Human-readable error message               |
| `error_type`  | `str`                       | RFC 7807 problem `type` URI                |
| `response`    | `requests.Response \| None` | Raw response object                        |

### Pagination

List endpoints that support pagination return data via a `PaginatedIterator` internally. The resource methods handle this transparently — `list()` methods return the first page, while `list_all()` (where available) collects all pages into a flat list.

The listings of `client.eab`, `client.identifiers`, `client.users`, `client.profiles` and `client.lockouts` return everything unless you pass `limit` or `offset`. Their filters and pages need ACMEEH 2.6.0 or newer: an older server ignores them and returns the whole list.

The pagination follows the `Link: <url>;rel="next"` header convention. Only the query string of the link is used: every request is sent to the configured `base_url`, so pagination keeps working behind a reverse proxy that makes the server advertise an internal host name, and the bearer token is never sent to the host named in a link. `PaginatedIterator` implements the Python iterator protocol — each call to `__next__()` fetches the next page and returns its items as a list. The `collect()` method fetches all pages and returns a flat list.

> **Note:** `list_all()` is available on `client.audit`, `client.accounts`, `client.orders`, `client.notifications`, `client.eab`, `client.identifiers`, `client.users`, `client.profiles` and `client.lockouts`; certificates use `client.certificates.search_all()`. ACMEEH before 2.3 sends wrong links: these methods and `--all` work around it, but a cursor passed by hand (`audit list --cursor`, `list_page()`) skips entries there. In the CLI, every list command and `certificates search` have `--all`.

### Thread Safety

`AcmeehAdminClient` is **not thread-safe**. Each thread should create its own client instance. The underlying `requests.Session` is shared across all resource objects within a single client, and concurrent access may lead to race conditions.

```python
# Correct: separate client per thread
import threading

def worker(token):
    client = AcmeehAdminClient("https://acme.internal", token=token)
    users = client.users.list()

threads = [threading.Thread(target=worker, args=(token,)) for _ in range(4)]
```

### Synchronous Only

The library is **synchronous** — all methods block until the HTTP response is received. There is no built-in async support. If you need async operations, run client calls in a thread pool:

```python
import asyncio
from concurrent.futures import ThreadPoolExecutor

executor = ThreadPoolExecutor(max_workers=4)

async def list_users_async(client):
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(executor, client.users.list)
```

### Connection Pooling and Proxies

The client uses a persistent `requests.Session` internally, which provides automatic **connection pooling** (keep-alive) across requests to the same server.

**Proxy support** is available via standard environment variables:

```bash
export HTTP_PROXY=http://proxy.internal:8080
export HTTPS_PROXY=http://proxy.internal:8080
export NO_PROXY=localhost,127.0.0.1
```

### Retries

The library does **not** implement automatic retries or exponential backoff. If you need retry logic, wrap calls with a library like [`tenacity`](https://github.com/jd/tenacity):

```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(3), wait=wait_exponential())
def get_users(client):
    return client.users.list()
```

---

## CLI

The `acmeeh-admin` CLI provides full access to the Admin API from the terminal.

### Global Options

```
Usage: acmeeh-admin [OPTIONS] COMMAND [ARGS]...

Options:
  --server TEXT              Server URL (env: ACMEEH_ADMIN_URL)
  --token TEXT               Bearer token (env: ACMEEH_ADMIN_TOKEN)
  --format [table|json]      Output format (default: table)
  --no-verify-ssl            Disable SSL certificate verification
  --api-prefix TEXT          Admin API path prefix (env: ACMEEH_ADMIN_API_PREFIX, default: /api)
  --version                  Show version and exit
  --help                     Show help and exit
```

### Configuration

The CLI stores configuration in `~/.acmeeh-admin.json`. Values are resolved in this priority order:

1. CLI flags (`--server`, `--token`, `--no-verify-ssl`, `--api-prefix`)
2. Environment variables (`ACMEEH_ADMIN_URL`, `ACMEEH_ADMIN_TOKEN`, `ACMEEH_ADMIN_VERIFY_SSL`, `ACMEEH_ADMIN_API_PREFIX`)
3. Config file (`~/.acmeeh-admin.json`)

The saved token, `verify_ssl` and `api_prefix` values are only used with the saved `server_url`: when `--server` or `ACMEEH_ADMIN_URL` names another server, the CLI does not send the token there (it prints a warning), verifies SSL and uses the `/api` prefix unless told otherwise.

The config file holds your bearer token, so it is created readable by its owner only (`0600`) on POSIX systems. `login` honours `--no-verify-ssl`, then `ACMEEH_ADMIN_VERIFY_SSL`, then the saved value.

Config file format (written automatically by `acmeeh-admin login`). Login saves `server_url`, `token`, `api_prefix`, and `verify_ssl`:

```json
{
  "server_url": "https://acme.internal",
  "token": "your-bearer-token",
  "api_prefix": "/api",
  "verify_ssl": true
}
```

Environment variables:

| Variable                    | Description                                           |
|-----------------------------|-------------------------------------------------------|
| `ACMEEH_ADMIN_URL`         | Server URL                                            |
| `ACMEEH_ADMIN_TOKEN`       | Bearer token                                          |
| `ACMEEH_ADMIN_VERIFY_SSL`  | SSL verification (`true`/`false`/`0`/`1`/`yes`/`no`) |
| `ACMEEH_ADMIN_API_PREFIX`  | Admin API path prefix (default: `/api`)               |

### Authentication

```bash
# Interactive login — prompts for username and password (and server URL if not already set)
acmeeh-admin login

# All subsequent commands use the saved token
acmeeh-admin users list

# Logout (revokes token on server and removes it from config; server URL is preserved;
# with no saved token it only says "Not logged in" and does not call the server)
acmeeh-admin logout

# Or pass credentials per-command
acmeeh-admin --server https://acme.internal --token <TOKEN> users list
```

### Names Instead of IDs

Wherever a command takes one of these, give the UUID or a unique name:

| Placeholder    | Also accepts                                                                      |
|----------------|-----------------------------------------------------------------------------------|
| `<EAB>`        | kid                                                                               |
| `<IDENTIFIER>` | Domain or IP address (`example.com`, `10.0.0.1`), optionally after `dns:` or `ip:` |
| `<PROFILE>`    | CSR profile name                                                                  |
| `<USER>`       | Username                                                                          |
| `<ACCOUNT>`    | JWK thumbprint, or the kid of its EAB                                             |

```bash
acmeeh-admin eab add-identifier web-prod-01 example.com
acmeeh-admin eab assign-profile web-prod-01 web-server
```

- Names match exactly. When nothing or several objects match, the command changes nothing and exits with code 1.
- One EAB credential can create several accounts: its kid is accepted as `<ACCOUNT>` only when it has created one, whatever its status. Otherwise the error lists the account IDs.
- A UUID with hyphens is always taken as an ID, even if a kid has that form. Other UUID forms (without hyphens, in braces) are taken as an ID when no name matches.
- Finding an account by thumbprint reads the whole account list.
- On Linux and macOS, quote names that contain `*`, or the shell may replace them with file names. On Windows, `acmeeh-admin` takes every argument as typed: `*`, `~` and `%VAR%` are replaced only if the shell does it, also in `-o`.
- A name or thumbprint that starts with `-` looks like an option: put `--` before it, after the options (`acmeeh-admin accounts get -- -Abc...`).

### Command Reference

#### `users` — Admin User Management

```bash
acmeeh-admin users list                          # List all admin users
acmeeh-admin users list --limit 50 --offset 50   # Paginate results (ACMEEH 2.6.0 or newer; also for profiles and lockouts)
acmeeh-admin users create <USERNAME> <EMAIL>     # Create user (default role: auditor)
acmeeh-admin users create <USERNAME> <EMAIL> --role admin
acmeeh-admin users get <USER>                 # Get user details
acmeeh-admin users update <USER> --role admin # Update user role
acmeeh-admin users update <USER> --enabled    # Enable user
acmeeh-admin users update <USER> --disabled   # Disable user
acmeeh-admin users update <USER> --email new@example.com  # Change the e-mail address (ACMEEH 2.6.0 or newer)
acmeeh-admin users delete <USER>              # Delete user (with confirmation)
acmeeh-admin users delete <USER> --yes        # Delete without confirmation (scripting)
acmeeh-admin users revoke-sessions <USER>        # Invalidate all their tokens, e.g. after a lost laptop (ACMEEH 2.5.0 or newer)
acmeeh-admin users me                            # Current user's profile
acmeeh-admin users reset-password                # Reset current user's password (invalidates all your tokens: log in again)
acmeeh-admin users reset-password <USER>         # Reset someone else's password and show it once (ACMEEH 2.6.0 or newer)
```

#### `lockouts` (Login Lockouts)

```bash
acmeeh-admin lockouts list                       # Admin logins blocked after too many failures
acmeeh-admin lockouts clear 192.0.2.10:jdoe      # Let that user try again at once from that address
```

> Needs ACMEEH 2.5.0 or newer.

#### `accounts` — ACME Accounts

```bash
acmeeh-admin accounts list                                  # List ACME accounts
acmeeh-admin accounts list --status valid                   # Filter by status
acmeeh-admin accounts list --eab-only --eab-kid web-prod-01 # Only EAB-bound, by kid
acmeeh-admin accounts list --contact mailto:ops@example.com # Filter by contact substring
acmeeh-admin accounts list --created-after 2026-01-01       # Created on/after date
acmeeh-admin accounts list --created-before 2026-04-01      # Created before date
acmeeh-admin accounts list --limit 50 --offset 0            # Paginate results
acmeeh-admin accounts list --all                           # Every page
acmeeh-admin accounts get <ACCOUNT>                      # Get a single account
acmeeh-admin accounts authorizations <ACCOUNT> --status valid --all  # Names the account can use without a new challenge (ACMEEH 2.6.0 or newer)
acmeeh-admin accounts check-identifier <ACCOUNT> www.example.com  # May it order this name? Exits with code 1 if not (ACMEEH 2.6.0 or newer)
acmeeh-admin accounts set-contacts <ACCOUNT> mailto:ops@example.com mailto:pki@example.com  # Replace every contact (ACMEEH 2.6.0 or newer)
acmeeh-admin accounts set-contacts <ACCOUNT> --clear        # Remove every contact
acmeeh-admin accounts revoke <ACCOUNT> --reason "retired host"  # Revoke (with confirmation, or --yes)
```

#### `orders` (ACME Orders)

```bash
acmeeh-admin orders list                                  # List ACME orders, newest first
acmeeh-admin orders list --status invalid --created-after 2026-12-28  # Recent failures
acmeeh-admin orders list --domain www.example.com         # Orders that contain this name (exact match)
acmeeh-admin orders list --account-id <ACCOUNT>           # Orders of one account
acmeeh-admin orders list --limit 50 --offset 50           # Paginate results
acmeeh-admin orders list --all                            # Every page
acmeeh-admin orders get <ORDER>                           # Challenges of an order and why they failed
acmeeh-admin orders cancel <ORDER> -d "INC-1234"          # Cancel a pending or ready order (with confirmation, or --yes; ACMEEH 2.6.0 or newer)
```

> The `orders` commands need ACMEEH 2.5.0 or newer.

#### `authorizations` (ACME Authorizations)

```bash
acmeeh-admin authorizations deactivate <AUTHORIZATION> -d "INC-1234"  # The account must validate the name again (with confirmation, or --yes)
```

> Needs ACMEEH 2.6.0 or newer. Certificates already issued stay valid. `acmeeh-admin accounts authorizations <ACCOUNT>` lists the IDs.

#### `audit` — Audit Log

```bash
acmeeh-admin audit list                                     # List recent audit entries
acmeeh-admin audit list --action login --since 2024-01-01   # Filter by action and date
acmeeh-admin audit list --user-id <USER> --limit 50           # Filter by user with page size
acmeeh-admin audit list --until 2024-06-01 --cursor <TOKEN> # Next page (the cursor is printed on stderr when more entries exist)
acmeeh-admin audit list --all --limit 200                  # Every page
acmeeh-admin audit nonces --client-ip 10.0.1.50 --since 2026-12-31  # Nonces used by an ACME client (needs nonce.audit_consumed, ACMEEH 2.6.1 or newer)
acmeeh-admin audit export                                                      # Export as NDJSON on stdout, whatever --format is (the server caps it)
acmeeh-admin audit export --action bulk_revoke                                 # Export filtered by action
acmeeh-admin audit export --user-id <USER>                                       # Export filtered by user
acmeeh-admin audit export --since 2024-01-01 --until 2024-02-01               # Export date range
acmeeh-admin audit export -o audit.json                                        # Write NDJSON to file
acmeeh-admin audit export --since 2024-01-01 --until 2024-02-01 -o audit.json  # Export date range to file
```

#### `eab` — EAB Credential Management

```bash
acmeeh-admin eab list                                        # List all EAB credentials
acmeeh-admin eab list --label cluster --not-revoked          # Filter by label and state (also --kid; ACMEEH 2.6.0 or newer)
acmeeh-admin eab list --limit 50 --offset 50                 # Paginate results (ACMEEH 2.6.0 or newer)
acmeeh-admin eab create <KID>                                # Create EAB credential
acmeeh-admin eab create <KID> --label "prod-01"              # Create with label
acmeeh-admin eab create <KID> --max-accounts 3 -d "INC-1234"  # Limit the accounts, record a ticket
acmeeh-admin eab get <EAB>                               # Get credential details
acmeeh-admin eab set-policy <EAB> --max-accounts 6       # Change the limit (N, unlimited, default)
acmeeh-admin eab set-label <EAB> "Web cluster"           # Change the label, "" removes it (ACMEEH 2.5.0 or newer)
acmeeh-admin eab rotate-hmac <EAB> -d "INC-1240: leaked"  # New HMAC key, same kid and accounts
acmeeh-admin eab revoke <EAB>                            # Revoke credential
acmeeh-admin eab add-identifier <EAB> <IDENTIFIER>     # Link an allowed identifier
acmeeh-admin eab remove-identifier <EAB> <IDENTIFIER>  # Unlink an allowed identifier
acmeeh-admin eab list-identifiers <EAB>                   # List linked identifiers
acmeeh-admin eab assign-profile <EAB> <PROFILE>        # Assign a CSR profile
acmeeh-admin eab unassign-profile <EAB>                   # Remove CSR profile assignment (auto-resolves profile ID)
acmeeh-admin eab get-profile <EAB>                        # Get assigned CSR profile
```

In `eab list`, `ACCOUNTS` shows active/created accounts. The limit applies to created accounts, revoked ones included.

`--description` (`-d`) records a reason or ticket number in the audit log. It is available on `eab create|revoke|rotate-hmac|set-policy|set-label|add-identifier|remove-identifier`, `identifiers create|delete|add-account|remove-account`, `accounts revoke|set-contacts`, `orders cancel`, `authorizations deactivate`, `certificates revoke|request-renewal`, `ca reset-circuit-breaker` and `system reload`.

> These features need an ACMEEH server with migration `013_eab_lifecycle`. An older server silently ignores `--description` and `--max-accounts` on `eab create`.

#### `identifiers` — Allowed Identifier Management

```bash
acmeeh-admin identifiers list                              # List all allowed identifiers
acmeeh-admin identifiers list --value www.example.com      # Is this name allowed? (exact match, also --type; ACMEEH 2.6.0 or newer)
acmeeh-admin identifiers list --limit 50 --offset 50       # Paginate results (ACMEEH 2.6.0 or newer)
acmeeh-admin identifiers create dns "*.example.com"        # Allow a DNS identifier
acmeeh-admin identifiers create ip 10.0.0.1                # Allow an IP identifier
acmeeh-admin identifiers get <IDENTIFIER>                          # Get identifier details
acmeeh-admin identifiers delete <IDENTIFIER>                       # Delete (with confirmation)
acmeeh-admin identifiers delete <IDENTIFIER> --yes                 # Delete without confirmation (scripting)
acmeeh-admin identifiers add-account <IDENTIFIER> <ACCOUNT>     # Link to ACME account
acmeeh-admin identifiers remove-account <IDENTIFIER> <ACCOUNT>  # Unlink from account
acmeeh-admin identifiers list-for-account <ACCOUNT>     # List identifiers for account
```

#### `profiles` — CSR Profile Management

```bash
acmeeh-admin profiles list                                       # List all profiles
acmeeh-admin profiles create "web-server" '{"authorized_keys":{"RSA":2048}}'   # Create profile
acmeeh-admin profiles create "web-server" '{"authorized_keys":{"RSA":2048}}' --description "Web servers"
acmeeh-admin profiles get <PROFILE>                           # Get profile details
acmeeh-admin profiles update <PROFILE> "new-name" '{"authorized_keys":{"EC.secp256r1":256}}'                     # Full replacement (keeps the current description)
acmeeh-admin profiles update <PROFILE> "new-name" '{"authorized_keys":{"EC.secp256r1":256}}' --description "EC profile"
acmeeh-admin profiles delete <PROFILE>                        # Delete (with confirmation)
acmeeh-admin profiles delete <PROFILE> --yes                  # Delete without confirmation (scripting)
acmeeh-admin profiles validate <PROFILE> <CSR_BASE64>         # Dry-run CSR validation
acmeeh-admin profiles assign-account <PROFILE> <ACCOUNT>   # Assign to account
acmeeh-admin profiles unassign-account <PROFILE> <ACCOUNT> # Unassign from account
acmeeh-admin profiles get-for-account <ACCOUNT>               # Get account's profile
```

#### `certificates` — Certificate Operations

```bash
acmeeh-admin certificates search                                   # List all certificates
acmeeh-admin certificates search --domain example.com              # Filter by domain
acmeeh-admin certificates search --status active --limit 10        # Filter by status
acmeeh-admin certificates search --expiring-before 2024-12-31      # Expiring soon
acmeeh-admin certificates search --account-id <ACCOUNT>            # Filter by account
acmeeh-admin certificates search --serial <SERIAL>                 # Filter by serial
acmeeh-admin certificates search --limit 20 --offset 40            # Paginate results
acmeeh-admin certificates search --fingerprint <SHA256_HEX>       # Filter by fingerprint
acmeeh-admin certificates search --all --limit 100                # Every page
acmeeh-admin certificates search --eab-kid web-prod-01             # Accounts created with this EAB (ACMEEH 2.6.0 or newer)
acmeeh-admin certificates search --issued-after 2026-12-01 --issued-before 2027-01-01  # By issue date (ACMEEH 2.6.0 or newer)
acmeeh-admin certificates search --public-key-fingerprint <SHA256_HEX>  # Every certificate of one key (ACMEEH 2.6.0 or newer)
acmeeh-admin certificates export --as csv -o certificates.csv      # Export the inventory, with the filters of "search" (ACMEEH 2.6.0 or newer)
acmeeh-admin certificates export --status active | jq -r .serial_number  # NDJSON on stdout by default, whatever --format is
acmeeh-admin certificates get <SERIAL>                             # Get by serial number
acmeeh-admin certificates get-by-fingerprint <SHA256_HEX>          # Get by fingerprint
acmeeh-admin certificates get-by-id <CERTIFICATE>                  # Get by ID, the certificate_id shown by "orders get" (ACMEEH 2.6.0 or newer)
acmeeh-admin certificates pem <SERIAL>                             # Print the PEM chain, whatever --format is (ACMEEH 2.5.0 or newer)
acmeeh-admin certificates pem <SERIAL> -o chain.pem                # Write it to a file
acmeeh-admin certificates revoke <SERIAL> --reason 4 -d "INC-1234"  # Revoke one (with confirmation, or --yes; ACMEEH 2.6.0 or newer)
acmeeh-admin certificates request-renewal '{"issued_before":"2026-06-01"}' -d "New CA"  # Preview, confirm, ask the ARI clients to renew now (ACMEEH 2.6.0 or newer)
acmeeh-admin certificates bulk-revoke '{"domain":"old.example.com"}' --dry-run  # Preview
acmeeh-admin certificates bulk-revoke '{"domain":"old.example.com"}' --reason 4 # Preview, confirm, revoke
acmeeh-admin certificates bulk-revoke '{"domain":"old.example.com"}' --reason 4 --yes  # No confirmation prompt
```

#### `notifications` — Notification Management

```bash
acmeeh-admin notifications list                          # List all notifications
acmeeh-admin notifications list --status failed           # Filter by status
acmeeh-admin notifications list --limit 20 --offset 40    # Paginate results
acmeeh-admin notifications list --all                    # Every page
acmeeh-admin notifications retry                          # Retry all failed notifications
acmeeh-admin notifications retry <NOTIFICATION>           # Retry a single one (ACMEEH 2.5.0 or newer)
acmeeh-admin notifications test                           # Send a test message to your own address (ACMEEH 2.6.0 or newer)
acmeeh-admin notifications purge                          # Purge sent notifications (30 days)
acmeeh-admin notifications purge --days 7                 # Purge older than 7 days
```

#### `crl` — CRL Management

```bash
acmeeh-admin crl status                          # Show the state of the CRL (ACMEEH 2.5.0 or newer)
acmeeh-admin crl rebuild                         # Force a CRL rebuild
```

#### `maintenance` — Maintenance Mode

```bash
acmeeh-admin maintenance status                  # Get current status
acmeeh-admin maintenance set on                  # Enable maintenance mode
acmeeh-admin maintenance set off                 # Disable maintenance mode
```

#### `ca` (Certificate Authority)

```bash
acmeeh-admin ca test-sign                        # Check that the CA can sign (with confirmation)
acmeeh-admin ca test-sign --yes                  # Without confirmation (scripting)
acmeeh-admin ca reset-circuit-breaker            # Call the CA again at once, on every node (ACMEEH 2.6.0 or newer)
```

> Needs ACMEEH 2.5.0 or newer. Each run issues a real one-day certificate that ACMEEH does not store. The command exits with code 1 when the CA fails.

#### `system` (Statistics and Server State)

```bash
acmeeh-admin system stats                        # Accounts, orders and certificates by state
acmeeh-admin system timeseries                   # Orders and certificates per day, last 30 days (ACMEEH 2.6.0 or newer)
acmeeh-admin system timeseries --since 2027-01-01 --until 2027-03-31  # Dates in the future show the certificates that will expire
acmeeh-admin system status                       # Version, circuit breaker, database pool, workers and hook counters of the process that answers
acmeeh-admin system config                       # Settings of the process that answers, without the secrets (ACMEEH 2.6.0 or newer)
acmeeh-admin system reload -d "INC-1234"         # Read the configuration file again, on every node (ACMEEH 2.6.0 or newer)
```

> The `system` commands need ACMEEH 2.5.0 or newer. The hook errors only count hooks that raise an exception: those that come with ACMEEH write their failures to the server log instead.

### Output Formats

The CLI supports two output formats:

**Table** (default) — human-readable aligned columns:

```
ID                                    USERNAME  EMAIL              ROLE     ENABLED
------------------------------------  --------  -----------------  -------  -------
a1b2c3d4-e5f6-7890-abcd-ef1234567890  admin     admin@example.com  admin    True
```

**JSON** (`--format json`) — machine-readable, suitable for piping to `jq`:

```bash
acmeeh-admin --format json users list | jq '.[].username'
```

Table format details:

- Column values longer than 60 characters are truncated with `...`, except the keys of `lockouts list`
- Line breaks and other control characters in a value are shown as escapes such as `\n`
- Empty result sets display `(no results)`
- Characters that the output encoding does not support (for example when redirecting to a file on Windows) are written as escapes such as `\u65e5`; set `PYTHONIOENCODING=utf-8` to keep them
- Single-record responses (e.g., `users get`, `users me`) are displayed as indented key-value pairs instead of a table
- Nested objects of the `system` commands are shown as dotted keys, such as `certificates.active`
- Column headers are automatically derived from JSON keys and displayed in uppercase
- The `--format` flag is a global option and must appear **before** the subcommand: `acmeeh-admin --format json users list`

### CLI Output Messages

Mutation commands (create, update, delete, assign, etc.) print specific messages to stdout upon success. These are useful for scripting and verification:

| Command                           | Output on Success                                       |
|-----------------------------------|---------------------------------------------------------|
| `login`                           | `Logged in as <username>`                               |
| `logout`                          | `Logged out.` (the saved token is only removed when it is the one that was revoked) |
| `users delete`                    | `User deleted.`                                         |
| `lockouts clear`                  | `Lockout lifted.`                                       |
| `identifiers delete`              | `Identifier deleted.`                                   |
| `identifiers add-account`         | `Account associated.`                                   |
| `identifiers remove-account`      | `Account removed.`                                      |
| `profiles delete`                 | `Profile deleted.`                                      |
| `profiles assign-account`         | `Profile assigned.`                                     |
| `profiles unassign-account`       | `Profile unassigned.`                                   |
| `profiles get-for-account`        | `No profile assigned.` (when no profile exists)         |
| `eab add-identifier`              | `OK`                                                    |
| `eab remove-identifier`           | `OK`                                                    |
| `eab assign-profile`              | `OK`                                                    |
| `eab unassign-profile`            | `OK` (or `No CSR profile assigned to this EAB credential.` if none exists) |
| `audit export -o <file>`          | `Exported <N> entries to <file>`                        |
| `certificates export -o <file>`   | `Certificates exported to <file>`                       |
| `certificates pem -o <file>`      | `Certificate chain written to <file>`                   |

Commands that return structured data (`create`, `get`, `list`, `search`, `me`, `reset-password`, `retry`, `purge`, `rebuild`, `status`, `set`, `revoke`, etc.) print the response in the selected `--format` (table or JSON).

### Exit Codes

| Code | Meaning |
|------|---------|
| `0`  | Success |
| `1`  | Error — API error, connection failure, certificates that `bulk-revoke` could not revoke (listed under `errors`) or did not get to (`remaining`), a notification that `notifications retry <NOTIFICATION>` could not send, a name that `accounts check-identifier` refuses, unreadable config file, or missing configuration |
| `2`  | Usage error — invalid option or argument (for example an unknown `--status`, invalid JSON for `FILTER_JSON`, or `users update` with nothing to update) |

All API errors and connection failures are caught by the `handle_errors` decorator and printed to stderr before exiting with code 1. Missing server URL also exits with code 1.

### CLI Examples

The following walkthroughs show common operator workflows with sample terminal output.

#### First-Time Setup

```bash
# Log in interactively — saves credentials to ~/.acmeeh-admin.json
$ acmeeh-admin login
Server URL: https://acme.internal
Username: admin
Password: ********
Logged in as admin

# Verify your session
$ acmeeh-admin users me
  id        a1b2c3d4-e5f6-7890-abcd-ef1234567890
  username  admin
  email     admin@example.com
  role      admin
  enabled   True
```

#### Onboarding a New Operator

```bash
# Create an auditor account
$ acmeeh-admin users create jdoe jdoe@example.com
  id        f7e6d5c4-b3a2-1098-7654-321fedcba098
  username  jdoe
  email     jdoe@example.com
  role      auditor
  enabled   True
  password  Xk9#mP2$vL5nQ8

# Promote to admin later
$ acmeeh-admin users update f7e6d5c4-b3a2-1098-7654-321fedcba098 --role admin
  id        f7e6d5c4-b3a2-1098-7654-321fedcba098
  username  jdoe
  email     jdoe@example.com
  role      admin
  enabled   True

# Disable an account
$ acmeeh-admin users update f7e6d5c4-b3a2-1098-7654-321fedcba098 --disabled
  id        f7e6d5c4-b3a2-1098-7654-321fedcba098
  username  jdoe
  email     jdoe@example.com
  role      admin
  enabled   False
```

#### Provisioning EAB Credentials for a New ACME Client

```bash
# Create credentials for a production host
$ acmeeh-admin eab create web-prod-01 --label "Production web server"
  id          c9d8e7f6-5a4b-3c2d-1e0f-a9b8c7d6e5f4
  kid         web-prod-01
  label       Production web server
  hmac_key    base64url-encoded-hmac-key-here
  revoked     False
  used        False
  created_at  2026-02-20T10:30:00Z

# List all credentials
$ acmeeh-admin eab list
ID                                    KID          LABEL                  REVOKED  MAX_ACCOUNTS  ACCOUNTS  CREATED_AT
------------------------------------  -----------  ---------------------  -------  ------------  --------  --------------------
c9d8e7f6-5a4b-3c2d-1e0f-a9b8c7d6e5f4  web-prod-01  Production web server  False    1             0/0       2026-02-20T10:30:00Z

# Revoke a compromised credential
$ acmeeh-admin eab revoke c9d8e7f6-5a4b-3c2d-1e0f-a9b8c7d6e5f4
  id       c9d8e7f6-5a4b-3c2d-1e0f-a9b8c7d6e5f4
  kid      web-prod-01
  revoked  True
```

#### Managing Identifier Allowlists

```bash
# Allow a wildcard domain and a specific IP
$ acmeeh-admin identifiers create dns "*.example.com"
  id                a1234567-b890-cdef-1234-567890abcdef
  identifier_type   dns
  identifier_value  *.example.com

$ acmeeh-admin identifiers create ip 10.0.1.50
  id                b2345678-c901-def0-2345-678901bcdef0
  identifier_type   ip
  identifier_value  10.0.1.50

# Restrict an identifier to a specific ACME account
$ acmeeh-admin identifiers add-account a1234567-b890-cdef-1234-567890abcdef acct-uuid-here
Account associated.

# View identifier details with linked accounts
$ acmeeh-admin identifiers get a1234567-b890-cdef-1234-567890abcdef
  id                a1234567-b890-cdef-1234-567890abcdef
  identifier_type   dns
  identifier_value  *.example.com
  account_ids       ['acct-uuid-here']
```

#### Setting Up CSR Profiles

```bash
# Create a profile enforcing RSA 2048+ keys and DNS names only
$ acmeeh-admin profiles create "web-server" \
    '{"authorized_keys":{"RSA":2048},"san_types":["DNS_NAME"]}' \
    --description "Standard web server profile"
  id           d4567890-ef12-3456-7890-abcdef123456
  name         web-server
  description  Standard web server profile
  created_at   2026-02-20T11:00:00Z

# Assign the profile to an ACME account
$ acmeeh-admin profiles assign-account d4567890-ef12-3456-7890-abcdef123456 acct-uuid-here
Profile assigned.

# Check which profile is assigned to an account
$ acmeeh-admin profiles get-for-account acct-uuid-here
  id           d4567890-ef12-3456-7890-abcdef123456
  name         web-server
  description  Standard web server profile
```

#### Certificate Operations

```bash
# Search for certificates expiring within 30 days
$ acmeeh-admin certificates search --expiring-before 2026-03-22 --status active --limit 5
SERIAL_NUMBER  SAN_VALUES              NOT_AFTER             REVOKED_AT
-------------  ----------------------  --------------------  ----------
1a2b3c         ['web.example.com']     2026-03-15T00:00:00Z
4d5e6f         ['api.example.com']     2026-03-20T00:00:00Z

# Inspect a specific certificate (serial exactly as listed above)
$ acmeeh-admin certificates get 1a2b3c
  serial_number   1a2b3c
  san_values      ['web.example.com']
  not_before      2025-03-15T00:00:00Z
  not_after       2026-03-15T00:00:00Z
  fingerprint     a1b2c3d4e5f6...
  account_id      acct-uuid-here
  order_id        order-uuid-here
  revoked_at      None
  revocation_reason  None

# Preview a bulk revocation (dry run)
$ acmeeh-admin certificates bulk-revoke '{"domain":"old.example.com"}' --dry-run
  dry_run                True
  matching_certificates  3
  serial_numbers         ['1a2b3c', '4d5e6f', '7a8b9c']

# Execute the bulk revocation (reason 4 = superseded)
$ acmeeh-admin certificates bulk-revoke '{"domain":"old.example.com"}' --reason 4
Revoke 3 certificate(s)? [y/N]: y
  errors         []
  remaining      0
  revoked        3
  total_matched  3
```

#### Revoking Every Certificate of a Leaked Key

A renewal can keep the same key, so revoking one certificate may not be enough. Compute the fingerprint of the public key, look at what uses it, then revoke:

```bash
$ openssl pkey -in leaked.key -pubout -outform DER | openssl dgst -sha256
$ acmeeh-admin certificates search --public-key-fingerprint <SHA256_HEX> --all
$ acmeeh-admin certificates bulk-revoke '{"public_key_fingerprint":"<SHA256_HEX>"}' --reason 1
```

Without the key, use `openssl x509 -in cert.pem -noout -pubkey | openssl pkey -pubin -outform DER | openssl dgst -sha256`. Reason 1 is keyCompromise. This needs ACMEEH 2.6.0 or newer.

#### Revoking Every Certificate of a Leaked EAB Credential

Revoke the credential and its accounts first, so that no new certificate is issued, then revoke the certificates of every account created with it:

```bash
$ acmeeh-admin eab revoke web-prod-01
$ acmeeh-admin certificates bulk-revoke '{"eab_kid":"web-prod-01"}' --reason 1
```

This needs ACMEEH 2.6.1 or newer.

#### Finding Out Why a Client Gets No Certificate

```bash
# Orders that failed since yesterday
$ acmeeh-admin orders list --status invalid --created-after 2026-12-28
ID                                    STATUS   IDENTIFIERS      CREATED_AT                 ACCOUNT_ID
------------------------------------  -------  ---------------  -------------------------  ------------------------------------
220e8400-e29b-41d4-a716-446655440070  invalid  www.example.com  2026-12-28T09:00:00+00:00  dd0e8400-e29b-41d4-a716-446655440030

# The reason (order fields shortened here)
$ acmeeh-admin orders get 220e8400-e29b-41d4-a716-446655440070
  id           220e8400-e29b-41d4-a716-446655440070
  identifiers  www.example.com
  status       invalid

IDENTIFIER       AUTHORIZATION  CHALLENGE  STATUS   RETRIES  UPDATED_AT
---------------  -------------  ---------  -------  -------  -------------------------
www.example.com  invalid        http-01    invalid  3        2026-12-28T09:01:12+00:00

Validation errors:
  www.example.com (http-01): Connection refused
```

An `invalid` order is final: once the cause is fixed, the client has to create a new one.

#### Audit Log Review

```bash
# Recent audit entries
$ acmeeh-admin audit list --limit 5
ID                                    ACTION          USER_ID                               CREATED_AT            DETAILS
------------------------------------  --------------  ------------------------------------  --------------------  -------
e1234567-...  login           a1b2c3d4-...  2026-02-20T09:00:00Z  {}
e2345678-...  bulk_revoke     a1b2c3d4-...  2026-02-20T09:15:00Z  {"revoked": 3, "reason": "SUPERSEDED", ...}
e3456789-...  create_eab      a1b2c3d4-...  2026-02-20T10:30:00Z  {"kid": "web-prod-01"}

# Export a date range to a file for compliance
$ acmeeh-admin audit export --since 2026-01-01 --until 2026-02-01 -o jan-audit.json
Exported 142 entries to jan-audit.json
```

#### Operational Tasks

```bash
# Enable maintenance mode before upgrades
$ acmeeh-admin maintenance set on
  maintenance_mode  True

$ acmeeh-admin maintenance status
  maintenance_mode  True

# Disable after upgrade
$ acmeeh-admin maintenance set off
  maintenance_mode  False

# Force a CRL rebuild after mass revocation
$ acmeeh-admin crl rebuild
  error          
  last_rebuild   0.0031
  revoked_count  3
  stale          False

# Retry failed email notifications
$ acmeeh-admin notifications retry
  retried  5

# Purge old notifications (older than 7 days)
$ acmeeh-admin notifications purge --days 7
  purged  23
```

#### Scripting with JSON Output

```bash
# Pipe JSON output to jq for scripting
$ acmeeh-admin --format json users list | jq '.[].username'
"admin"
"jdoe"

# Extract expiring certificate serials into a variable
$ SERIALS=$(acmeeh-admin --format json certificates search \
    --expiring-before 2026-03-22 --status active | jq -r '.[].serial_number')

# Loop over results
$ for serial in $SERIALS; do
    echo "Notifying owner of $serial..."
  done

# One-liner: count active EAB credentials
$ acmeeh-admin --format json eab list | jq '[.[] | select(.revoked == false)] | length'
3

# Use with environment variables (e.g., in CI/CD)
$ export ACMEEH_ADMIN_URL=https://acme.internal
$ export ACMEEH_ADMIN_TOKEN=your-bearer-token
$ acmeeh-admin --format json certificates search --status active | jq length
42

# Without SSL verification (self-signed dev certs)
$ acmeeh-admin --no-verify-ssl --server https://localhost:8443 users me

# Bypass confirmation prompts for automated deletions (--yes)
$ acmeeh-admin users delete $USER_ID --yes
$ acmeeh-admin identifiers delete $ID --yes
$ acmeeh-admin profiles delete $PROFILE_ID --yes
```

---

## Architecture

```
acmeeh_admin/
  __init__.py            # Public API: AcmeehAdminClient, exceptions
  client.py              # AcmeehAdminClient — main entry point
  _http.py               # HttpSession — requests wrapper, auth, error parsing
  _pagination.py         # PaginatedIterator — Link header pagination
  exceptions.py          # Exceptions and warnings of the public API
  resources/
    _base.py             # BaseResource — shared base for all resource classes
    auth.py              # AuthResource — login/logout
    users.py             # UsersResource — admin user CRUD
    lockouts.py          # LockoutsResource, admin login lockouts
    accounts.py          # AccountsResource — ACME accounts
    orders.py            # OrdersResource, ACME orders
    audit.py             # AuditResource — audit log queries and export
    eab.py               # EabResource — EAB credential management
    identifiers.py       # IdentifiersResource — allowed identifier management
    profiles.py          # ProfilesResource — CSR profile management
    certificates.py      # CertificatesResource — certificate search and bulk ops
    notifications.py     # NotificationsResource — notification management
    crl.py               # CrlResource — CRL status and rebuild
    maintenance.py       # MaintenanceResource — maintenance mode toggle
    ca.py                # CaResource, CA test signing
    system.py            # SystemResource, statistics and server state
  cli/
    main.py              # CLI entry point (click group)
    config.py            # ~/.acmeeh-admin.json management
    output.py            # Table and JSON formatting
    _helpers.py          # pass_client, handle_errors decorators
    auth.py              # login/logout commands
    users.py             # users command group
    lockouts.py          # lockouts command group
    accounts.py          # accounts command group
    orders.py            # orders command group
    audit.py             # audit command group
    eab.py               # eab command group
    identifiers.py       # identifiers command group
    profiles.py          # profiles command group
    certificates.py      # certificates command group
    notifications.py     # notifications command group
    crl.py               # crl command group
    maintenance.py       # maintenance command group
    ca.py                # ca command group
    system.py            # system command group
```

The library follows a layered architecture:

1. **`HttpSession`** handles HTTP transport, base URL joining, bearer token injection, SSL config, timeouts, and RFC 7807 error parsing.
2. **Resource classes** map 1:1 to API endpoint groups. Each resource receives the `HttpSession` and exposes typed methods.
3. **`AcmeehAdminClient`** is the top-level facade that composes all resources.
4. **CLI** uses Click decorators. The `pass_client` helper constructs an `AcmeehAdminClient` from the resolved configuration, and `handle_errors` provides clean error output.

---

## REST API Endpoints

The following table lists every REST endpoint the library wraps. All paths are relative to the configured `api_prefix` (default: `/api`).

### Authentication

| Method | Path               | Library Method               | CLI Command          |
|--------|--------------------|------------------------------|----------------------|
| POST   | `/auth/login`      | `client.login()`             | `acmeeh-admin login` |
| POST   | `/auth/logout`     | `client.logout()`            | `acmeeh-admin logout`|

### Users

| Method | Path                 | Library Method                 | CLI Command                  |
|--------|----------------------|--------------------------------|------------------------------|
| GET    | `/users`             | `client.users.list()`          | `users list`                 |
| POST   | `/users`             | `client.users.create()`        | `users create`               |
| GET    | `/users/{id}`        | `client.users.get()`           | `users get`                  |
| PATCH  | `/users/{id}`        | `client.users.update()`        | `users update`               |
| DELETE | `/users/{id}`        | `client.users.delete()`        | `users delete`               |
| POST   | `/users/{id}/revoke-sessions` | `client.users.revoke_sessions()` | `users revoke-sessions` |
| POST   | `/users/{id}/reset-password` | `client.users.reset_password()` | `users reset-password <USER>` |
| GET    | `/me`                | `client.users.me()`            | `users me`                   |
| POST   | `/me/reset-password` | `client.users.reset_password()`| `users reset-password`       |

### Login Lockouts

| Method | Path                    | Library Method            | CLI Command      |
|--------|-------------------------|---------------------------|------------------|
| GET    | `/login-lockouts`       | `client.lockouts.list()`  | `lockouts list`  |
| DELETE | `/login-lockouts/{key}` | `client.lockouts.clear()` | `lockouts clear` |

### ACME Accounts

| Method | Path                  | Library Method            | CLI Command      |
|--------|-----------------------|---------------------------|------------------|
| GET    | `/accounts`           | `client.accounts.list()`  | `accounts list`  |
| GET    | `/accounts/{id}`      | `client.accounts.get()`   | `accounts get`   |
| POST   | `/accounts/{id}/revoke` | `client.accounts.revoke()` | `accounts revoke` |
| PUT    | `/accounts/{id}/contacts` | `client.accounts.set_contacts()` | `accounts set-contacts` |
| GET    | `/accounts/{id}/check-identifier` | `client.accounts.check_identifier()` | `accounts check-identifier` |
| GET    | `/accounts/{id}/authorizations` | `client.accounts.list_authorizations()` | `accounts authorizations` |
| POST   | `/authorizations/{id}/deactivate` | `client.authorizations.deactivate()` | `authorizations deactivate` |

### ACME Orders

| Method | Path           | Library Method           | CLI Command         |
|--------|----------------|--------------------------|---------------------|
| GET    | `/orders`      | `client.orders.list()`   | `orders list`       |
| GET    | `/orders` (all) | `client.orders.list_all()` | `orders list --all` |
| GET    | `/orders/{id}` | `client.orders.get()`    | `orders get`        |
| POST   | `/orders/{id}/cancel` | `client.orders.cancel()` | `orders cancel` |

### Audit Log

| Method | Path                | Library Method           | CLI Command    |
|--------|---------------------|--------------------------|----------------|
| GET    | `/audit-log`        | `client.audit.list()`    | `audit list`   |
| GET    | `/audit-log` (all)  | `client.audit.list_all()`| `audit list --all` |
| POST   | `/audit-log/export` | `client.audit.export()`  | `audit export` |
| GET    | `/nonce-audit`      | `client.audit.nonces()`  | `audit nonces` |
| GET    | `/nonce-audit` (all) | `client.audit.nonces_all()` | `audit nonces --all` |

### EAB Credentials

| Method | Path                                               | Library Method                        | CLI Command                |
|--------|-----------------------------------------------------|---------------------------------------|----------------------------|
| GET    | `/eab`                                              | `client.eab.list()`                   | `eab list`                 |
| POST   | `/eab`                                              | `client.eab.create()`                 | `eab create`               |
| GET    | `/eab/{id}`                                         | `client.eab.get()`                    | `eab get`                  |
| PATCH  | `/eab/{id}`                                         | `client.eab.set_max_accounts()`       | `eab set-policy`           |
| PATCH  | `/eab/{id}`                                         | `client.eab.set_label()`              | `eab set-label`            |
| POST   | `/eab/{id}/rotate-hmac`                             | `client.eab.rotate_hmac()`            | `eab rotate-hmac`          |
| POST   | `/eab/{id}/revoke`                                  | `client.eab.revoke()`                 | `eab revoke`               |
| PUT    | `/eab/{id}/allowed-identifiers/{identifier_id}`     | `client.eab.add_identifier()`         | `eab add-identifier`       |
| DELETE | `/eab/{id}/allowed-identifiers/{identifier_id}`     | `client.eab.remove_identifier()`      | `eab remove-identifier`    |
| GET    | `/eab/{id}/allowed-identifiers`                     | `client.eab.list_identifiers()`       | `eab list-identifiers`     |
| PUT    | `/eab/{id}/csr-profile/{profile_id}`                | `client.eab.assign_csr_profile()`     | `eab assign-profile`       |
| DELETE | `/eab/{id}/csr-profile/{profile_id}`                | `client.eab.unassign_csr_profile()`   | `eab unassign-profile` *   |
| GET    | `/eab/{id}/csr-profile`                             | `client.eab.get_csr_profile()`        | `eab get-profile`          |

> \* The `eab unassign-profile` CLI command only takes `<EAB>`. It automatically looks up the currently assigned profile and resolves the `profile_id` before calling the DELETE endpoint. If no profile is assigned, it prints a message and exits without making a request.

### Allowed Identifiers

| Method | Path                                                    | Library Method                           | CLI Command                      |
|--------|----------------------------------------------------------|------------------------------------------|----------------------------------|
| GET    | `/allowed-identifiers`                                   | `client.identifiers.list()`              | `identifiers list`               |
| POST   | `/allowed-identifiers`                                   | `client.identifiers.create()`            | `identifiers create`             |
| GET    | `/allowed-identifiers/{id}`                              | `client.identifiers.get()`               | `identifiers get`                |
| DELETE | `/allowed-identifiers/{id}`                              | `client.identifiers.delete()`            | `identifiers delete`             |
| PUT    | `/allowed-identifiers/{id}/accounts/{account_id}`        | `client.identifiers.add_account()`       | `identifiers add-account`        |
| DELETE | `/allowed-identifiers/{id}/accounts/{account_id}`        | `client.identifiers.remove_account()`    | `identifiers remove-account`     |
| GET    | `/accounts/{account_id}/allowed-identifiers`             | `client.identifiers.list_for_account()`  | `identifiers list-for-account`   |

### CSR Profiles

| Method | Path                                              | Library Method                         | CLI Command                     |
|--------|---------------------------------------------------|----------------------------------------|---------------------------------|
| GET    | `/csr-profiles`                                   | `client.profiles.list()`               | `profiles list`                 |
| POST   | `/csr-profiles`                                   | `client.profiles.create()`             | `profiles create`               |
| GET    | `/csr-profiles/{id}`                              | `client.profiles.get()`                | `profiles get`                  |
| PUT    | `/csr-profiles/{id}`                              | `client.profiles.update()`             | `profiles update`               |
| DELETE | `/csr-profiles/{id}`                              | `client.profiles.delete()`             | `profiles delete`               |
| POST   | `/csr-profiles/{id}/validate`                     | `client.profiles.validate()`           | `profiles validate`             |
| PUT    | `/csr-profiles/{id}/accounts/{account_id}`        | `client.profiles.assign_account()`     | `profiles assign-account`       |
| DELETE | `/csr-profiles/{id}/accounts/{account_id}`        | `client.profiles.unassign_account()`   | `profiles unassign-account`     |
| GET    | `/accounts/{account_id}/csr-profile`              | `client.profiles.get_for_account()`    | `profiles get-for-account`      |

### Certificates

| Method | Path                                       | Library Method                          | CLI Command                        |
|--------|--------------------------------------------|-----------------------------------------|------------------------------------|
| GET    | `/certificates`                            | `client.certificates.search()`          | `certificates search`              |
| GET    | `/certificates/export`                     | `client.certificates.export()`          | `certificates export`              |
| GET    | `/certificates/{serial}`                   | `client.certificates.get_by_serial()`   | `certificates get`                 |
| GET    | `/certificates/by-fingerprint/{fp}`        | `client.certificates.get_by_fingerprint()` | `certificates get-by-fingerprint` |
| GET    | `/certificates/by-id/{id}`                 | `client.certificates.get_by_id()`       | `certificates get-by-id`           |
| GET    | `/certificates/{serial}/pem`               | `client.certificates.get_pem()`         | `certificates pem`                 |
| POST   | `/certificates/{serial}/revoke`            | `client.certificates.revoke()`          | `certificates revoke`              |
| POST   | `/certificates/request-renewal`            | `client.certificates.request_renewal()` | `certificates request-renewal`     |
| POST   | `/certificates/bulk-revoke`                | `client.certificates.bulk_revoke()`     | `certificates bulk-revoke`         |

### Notifications

| Method | Path                     | Library Method                     | CLI Command              |
|--------|--------------------------|-------------------------------------|--------------------------|
| GET    | `/notifications`         | `client.notifications.list()`       | `notifications list`     |
| POST   | `/notifications/retry`   | `client.notifications.retry()`      | `notifications retry`    |
| POST   | `/notifications/{id}/retry` | `client.notifications.retry_one()` | `notifications retry <NOTIFICATION>` |
| POST   | `/notifications/test`    | `client.notifications.send_test()`  | `notifications test`     |
| POST   | `/notifications/purge`   | `client.notifications.purge()`      | `notifications purge`    |

### CRL

| Method | Path            | Library Method         | CLI Command    |
|--------|-----------------|------------------------|----------------|
| GET    | `/crl`          | `client.crl.get_status()` | `crl status` |
| POST   | `/crl/rebuild`  | `client.crl.rebuild()` | `crl rebuild`  |

### Maintenance

| Method | Path             | Library Method                       | CLI Command          |
|--------|------------------|--------------------------------------|----------------------|
| GET    | `/maintenance`   | `client.maintenance.get_status()`    | `maintenance status` |
| POST   | `/maintenance`   | `client.maintenance.set_status()`    | `maintenance set`    |

### Certificate Authority

| Method | Path            | Library Method          | CLI Command    |
|--------|-----------------|-------------------------|----------------|
| POST   | `/ca/test-sign` | `client.ca.test_sign()` | `ca test-sign` |
| POST   | `/ca/circuit-breaker/reset` | `client.ca.reset_circuit_breaker()` | `ca reset-circuit-breaker` |

### System

| Method | Path             | Library Method                | CLI Command      |
|--------|------------------|-------------------------------|------------------|
| GET    | `/stats`         | `client.system.get_stats()`   | `system stats`   |
| GET    | `/stats/timeseries` | `client.system.get_timeseries()` | `system timeseries` |
| GET    | `/system/status` | `client.system.get_status()`  | `system status`  |
| GET    | `/system/config` | `client.system.get_config()`  | `system config`  |
| POST   | `/system/reload` | `client.system.reload()`      | `system reload`  |

---

## Testing

Run the test suite:

```bash
pip install -e ".[dev]"
pytest tests/
```

Tests use the [`responses`](https://github.com/getsentry/responses) library to mock HTTP calls without hitting a real server.

### Test Structure

```
tests/
  conftest.py                   # Shared fixtures (mocked_responses, client)
  test_client.py                # AcmeehAdminClient composition and auth delegation
  test_http.py                  # HttpSession transport, URL joining, error parsing
  test_http_extended.py         # Timeout, connection errors, SSL config
  test_pagination.py            # Link header parsing
  test_pagination_iterator.py   # PaginatedIterator multi-page collection
  resources/
    test_auth.py                # Login/logout token handling
    test_users.py               # Admin user CRUD
    test_lockouts.py            # Admin login lockouts
    test_accounts.py            # ACME account list and get
    test_orders.py              # ACME order list and get
    test_audit.py               # Audit log listing and export
    test_audit_extended.py      # Audit list_all pagination and export filters
    test_eab.py                 # EAB credential management
    test_eab_extended.py        # EAB identifier/profile linkage
    test_identifiers.py         # Allowed identifier management
    test_profiles.py            # CSR profile management
    test_certificates.py        # Certificate search and bulk revoke
    test_notifications.py       # Notification list, retry, purge
    test_notifications_extended.py # Notification filter edge cases
    test_crl.py                 # CRL status and rebuild
    test_maintenance.py         # Maintenance mode toggle
    test_ca.py                  # CA test signing
    test_system.py              # Statistics and server state
  cli/
    conftest.py                 # CLI test fixtures (Click CliRunner)
    test_main.py                # CLI group and global options
    test_config.py              # Config file load/save/resolution
    test_helpers.py             # pass_client and handle_errors decorators
    test_output.py              # Table and JSON formatting
    test_auth.py                # login/logout commands
    test_users.py               # users command group
    test_lockouts.py            # lockouts command group
    test_accounts.py            # accounts command group
    test_orders.py              # orders command group
    test_audit.py               # audit command group
    test_eab.py                 # eab command group
    test_identifiers.py         # identifiers command group
    test_profiles.py            # profiles command group
    test_certificates.py        # certificates command group
    test_notifications.py       # notifications command group
    test_crl.py                 # crl command group
    test_maintenance.py         # maintenance command group
    test_ca.py                  # ca command group
    test_system.py              # system command group
```

Run a specific test file or test:

```bash
pytest tests/test_client.py
pytest tests/resources/test_eab.py -k "test_revoke"
pytest tests/ -v           # Verbose output
```

## Security Considerations

### Token Storage

The CLI stores bearer tokens in **plaintext** in `~/.acmeeh-admin.json`. Ensure this file has restrictive permissions:

```bash
chmod 600 ~/.acmeeh-admin.json
```

On shared systems, prefer the `ACMEEH_ADMIN_TOKEN` environment variable over the config file. Avoid the `--token` CLI flag there: command-line arguments can be visible to other users in the process list.

### SSL Verification

When `verify_ssl=False` is set (or `--no-verify-ssl` is used), the library suppresses `urllib3` InsecureRequestWarning messages. This is intended for development environments with self-signed certificates. **Always enable SSL verification in production.**

### Sensitive Response Data

Certain API responses contain secrets that are only available once:

- `users create` — returns the generated password in the response
- `eab create` — returns the HMAC key in the response
- `users reset-password` — returns the new password in the response

These values are not retrievable again. Store them securely immediately after creation.

---

## Troubleshooting

### Connection Refused

```
Connection error: Cannot connect to https://acme.internal: ...
```

- Verify the server URL is correct and the ACMEEH server is running.
- Check firewall rules and network connectivity.
- If behind a proxy, set `HTTP_PROXY`/`HTTPS_PROXY` environment variables.

### SSL Certificate Errors

```
Connection error: Cannot connect to https://acme.internal: SSLError(...)
```

- For self-signed development certificates, use `--no-verify-ssl` (CLI) or `verify_ssl=False` (library).
- In production, install the CA certificate in the system trust store instead of disabling verification.

### Authentication Failures

```
Error [401]: Unauthorized
```

- Token may have expired — run `acmeeh-admin login` to get a fresh token.
- Verify the token is being resolved correctly: check `--token` flag, `ACMEEH_ADMIN_TOKEN` env var, and `~/.acmeeh-admin.json`.
- Confirm the user account is enabled: `acmeeh-admin users me`.

### Unreadable Config File

```
Error: Cannot read the config file ~/.acmeeh-admin.json (...). Fix or delete it, then run 'acmeeh-admin login'.
```

- The config file is not valid JSON. Fix it or delete it, then log in again.

### Missing Server URL

```
Error: No server URL. Use --server, ACMEEH_ADMIN_URL, or 'acmeeh-admin login'.
```

- Run `acmeeh-admin login` to save the server URL to the config file, or pass `--server` explicitly, or set `ACMEEH_ADMIN_URL`.

### JSON Parse Errors in CLI

```
Error: Invalid value for 'FILTER_JSON': invalid JSON (...)
```

The command exits with code 2.

- When passing JSON arguments (e.g., `bulk-revoke`, `profiles create`), ensure the JSON string is valid and properly quoted for your shell:
  ```bash
  # Correct (single quotes around JSON)
  acmeeh-admin profiles create "name" '{"authorized_keys":{"RSA":2048}}'

  # Windows cmd (escaped double quotes)
  acmeeh-admin profiles create "name" "{\"authorized_keys\":{\"RSA\":2048}}"
  ```

---

## Contributing

### Development Setup

```bash
git clone <repo-url>
cd acmeeh-admin
pip install -e ".[dev]"
```

### Running Tests

```bash
pytest tests/                              # Full test suite
pytest tests/ -v                           # Verbose output
pytest tests/test_client.py                # Single file
pytest tests/resources/test_eab.py -k "test_revoke"  # Single test
```

### Code Style

- Type annotations on all public methods (Python 3.10+ union syntax `X | Y`)
- `from __future__ import annotations` in all modules (except `__init__.py`)
- Private modules prefixed with underscore (`_http.py`, `_pagination.py`, `_helpers.py`)
- Resource classes inherit from `BaseResource`
- CLI commands use `@handle_errors` and `@pass_client` decorators
- Confirmation prompts on destructive CLI operations (`delete`, `accounts revoke`, `certificates bulk-revoke`), asked once the object is found (skippable with `--yes`)

### Project Layout

- Source code lives in `src/acmeeh_admin/` (src layout)
- Tests mirror the source structure under `tests/`
- Build configuration is in `pyproject.toml` (setuptools backend)

---

## License

MIT

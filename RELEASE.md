# ACMEEH-admin v1.1.0 Release Notes

Python client library and CLI for the [ACMEEH](https://github.com/miichoow/ACMEEH) Admin API.

## Security fixes

- A `~/.netrc` entry for the server no longer replaces the bearer token, and netrc passwords are never sent.
- The saved token, `verify_ssl` and `api_prefix` values are only used with the server they were saved for.
- Identifiers, serials and fingerprints are percent-encoded in URL paths.
- Pagination always uses the configured server URL, not the host named in a `Link` header.
- The CLI config file is created with `0600` permissions.

## New features

- ACME account inspection: `client.accounts` and `acmeeh-admin accounts`.
- `list_all()` / `search_all()` helpers and the `--all` CLI option.
- `audit.list_page()` returns the next cursor, which `audit list` also prints.
- `bulk_revoke(confirm_count=...)` to revoke more than 100 certificates; the CLI passes the count from its dry run.
- `certificates search --fingerprint`.
- `AcmeehExportTruncatedWarning` when the server reports a cut audit export.

## Behaviour changes

Check these before upgrading scripts:

- `audit export` writes NDJSON to stdout whatever `--format` is (it printed a table, or a JSON array).
- With `--server` or `ACMEEH_ADMIN_URL` naming another server than the saved one, pass a token or log in again, and pass `--api-prefix` if it is not `/api`.
- `notifications list --status` accepts only `pending`, `sent` and `failed`, and exits with code 2 otherwise.
- `certificates bulk-revoke` refuses an empty filter, always makes a dry run first and asks for confirmation (skip it with `--yes`).
- `certificates bulk-revoke` exits with code 1 when some certificates could not be revoked.
- An empty response where JSON is expected raises `AcmeehAdminError`.

## Other fixes

- A redirect that would turn a write into a `GET` is reported as an error: it used to look like a success although nothing was done.
- Connection drops, non-JSON responses, unwritable output files, invalid tokens and a corrupt config file are reported as errors instead of tracebacks.
- Characters that the output encoding does not support are escaped instead of aborting the command (redirected output on Windows).
- Line breaks and control characters in a value are escaped in table output.
- A malformed server URL is reported as an error instead of a traceback.
- A login answer without a token is reported as an error instead of a traceback.
- An API prefix written without a leading slash is accepted.
- `logout` and `users reset-password` keep or clear the saved token correctly.
- `profiles update` without `--description` keeps the current description.

## Compatibility

- Python 3.10, 3.11, 3.12, 3.13
- Requires `requests >=2.28,<3` and `click >=8.1,<9`
- ACMEEH v2.4.1 Admin API. The export truncation warning needs a server that sends `X-Export-Truncated`, which v2.4.1 does not.

## Installation

```bash
pip install acmeeh-admin
```

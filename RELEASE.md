# ACMEEH-admin v1.2.0 Release Notes

Python client library and CLI for the [ACMEEH](https://github.com/miichoow/ACMEEH) Admin API.

## Behaviour changes

Check these before upgrading scripts:

- `certificates bulk-revoke` no longer has `--confirm-count`: it always makes a dry run first, passes the count itself and asks for confirmation. Unattended scripts must pass `--yes`.
- `certificates bulk-revoke` refuses an empty filter.
- On Windows, arguments are taken as typed: `*`, `~` and `%VAR%` are no longer replaced by `acmeeh-admin`, also in `-o ~/file`.
- An empty `--user-id` or `--account-id` is an error instead of no filter.
- `delete` and `accounts revoke` look up the object before asking for confirmation.
- The `eab list` table shows `max_accounts` and `accounts` instead of `used`. The JSON output is unchanged.

## New features

- Names instead of UUIDs in the CLI: an EAB kid, a domain or IP address, a CSR profile name, a username, or an account's JWK thumbprint or kid. UUIDs keep working. When nothing or several objects match, nothing is changed.
- The same lookups in the library: `client.resolve` and `AcmeehLookupError`.
- `eab rotate-hmac`, `eab set-policy`, `eab create --max-accounts` and `accounts revoke`.
- `--description` on EAB, identifier and account operations, kept in the audit log and shown by `audit list`.

## Fixes

- On Windows, `identifiers create dns "*.example.com"` could create another domain when a file of the current folder matched the pattern.
- With ACMEEH before 2.3, `--all`, `list_all()` and `search_all()` return every entry, with the filters applied. They used to repeat or miss entries, and to add entries that did not match.

## Compatibility

- Python 3.10, 3.11, 3.12, 3.13
- Requires `requests >=2.28,<3`, `click >=8.1,<9` and `idna >=2.5,<4`
- Tested with ACMEEH 2.1.0 and with the development version that follows 2.4.2.
- `eab rotate-hmac`, `eab set-policy`, `--max-accounts`, `accounts revoke` and recorded descriptions need an ACMEEH release later than 2.4.2.

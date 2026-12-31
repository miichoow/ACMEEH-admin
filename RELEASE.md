# ACMEEH-admin v1.4.1 Release Notes

Python client library and CLI for the [ACMEEH](https://github.com/miichoow/ACMEEH) Admin API.

## New features

These need ACMEEH 2.6.0 or newer, or 2.6.1 where noted. Each one is also available in the library.

- `certificates export`: write every matching certificate as NDJSON or CSV.
- `certificates revoke` and `certificates get-by-id`: revoke or show a single certificate.
- `certificates request-renewal`: ask the ACME clients to renew certificates now, through ARI.
- `certificates bulk-revoke` and `certificates request-renewal`: filter by EAB credential with `eab_kid`. `bulk-revoke` repeats its request until the server has handled every certificate. Needs ACMEEH 2.6.1.
- `certificates search`: filter by public key, EAB credential and issue date. An older server ignores these filters and returns certificates that do not match.
- `orders cancel`, `authorizations deactivate` and `accounts authorizations`: act on the orders and authorizations of an account.
- `accounts set-contacts`: replace the contacts of an account.
- `accounts check-identifier`: check whether an account may order a name.
- `users reset-password <USER>` and `users update --email`: reset the password or change the address of another admin user.
- `system config` and `system reload`: show the running settings without the secrets, and read the configuration file again on every node.
- `system timeseries`: count the orders and certificates per day.
- `system status` shows the hooks and their counters.
- `audit nonces`: list the nonces that ACME clients have used, when the server records them. Needs ACMEEH 2.6.1.
- `ca reset-circuit-breaker`: call the CA again without waiting for the recovery timeout.
- `notifications test`: send a test message to your own address.
- `--limit`, `--offset` and `--all` on the lists of users, EAB credentials, allowed identifiers, CSR profiles and lockouts. EAB credentials and identifiers also have filters.

## Compatibility

- Python 3.10, 3.11, 3.12, 3.13
- Requires `requests >=2.28,<3`, `click >=8.1,<9` and `idna >=2.5,<4`
- Tested with the code released as ACMEEH 2.6.1. The commands of version 1.3.0 still work with ACMEEH 2.5.0.

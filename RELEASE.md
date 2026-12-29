# ACMEEH-admin v1.3.0 Release Notes

Python client library and CLI for the [ACMEEH](https://github.com/miichoow/ACMEEH) Admin API.

## Behaviour changes

Check these before upgrading scripts:

- Confirmation prompts are written to stderr instead of stdout.
- `notifications retry` waits up to 120 seconds for the server, or longer if the client has a longer timeout. It used to give up after 30 seconds by default.

## New features

These need ACMEEH 2.5.0 or newer. Each one is also available in the library.

- `orders list` and `orders get`: find an ACME order and see why its validation failed.
- `certificates pem`: download the PEM chain of a certificate.
- `lockouts list` and `lockouts clear`: see and lift the admin logins blocked after too many failures.
- `users revoke-sessions`: invalidate every token of a user.
- `eab set-label`: change the label of an EAB credential.
- `notifications retry <NOTIFICATION>`: send a single failed notification again.
- `ca test-sign`: check that the CA can sign. Each run issues a real one-day certificate.
- `crl status`, `system stats` and `system status`: look at the CRL, the statistics and the state of the server.

## Fixes

- With `--format json`, the output of a command that asks for confirmation is valid JSON.
- `login`, `logout` and `users reset-password` no longer crash when the config file cannot be written.

## Compatibility

- Python 3.10, 3.11, 3.12, 3.13
- Requires `requests >=2.28,<3`, `click >=8.1,<9` and `idna >=2.5,<4`
- Tested with the code released as ACMEEH 2.5.0.

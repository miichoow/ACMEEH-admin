"""Requests sent for the EAB limit, rotation, account revocation and descriptions."""

from __future__ import annotations

import json

import pytest
import responses

from tests.conftest import ADMIN_PREFIX

DESCRIBED = {"description": "INC-1234"}

# (call, method, path, body without description)
OPERATIONS = [
    (lambda c, **k: c.eab.revoke("e", **k), "POST", "/eab/e/revoke", None),
    (lambda c, **k: c.eab.rotate_hmac("e", **k), "POST", "/eab/e/rotate-hmac", None),
    (
        lambda c, **k: c.eab.set_max_accounts("e", None, **k),
        "PATCH",
        "/eab/e",
        {"max_accounts": None},
    ),
    (
        lambda c, **k: c.eab.add_identifier("e", "i", **k),
        "PUT",
        "/eab/e/allowed-identifiers/i",
        None,
    ),
    (
        lambda c, **k: c.eab.remove_identifier("e", "i", **k),
        "DELETE",
        "/eab/e/allowed-identifiers/i",
        None,
    ),
    (
        lambda c, **k: c.identifiers.create("dns", "a.lu", **k),
        "POST",
        "/allowed-identifiers",
        {"type": "dns", "value": "a.lu"},
    ),
    (
        lambda c, **k: c.identifiers.delete("i", **k),
        "DELETE",
        "/allowed-identifiers/i",
        None,
    ),
    (
        lambda c, **k: c.identifiers.add_account("i", "a", **k),
        "PUT",
        "/allowed-identifiers/i/accounts/a",
        None,
    ),
    (
        lambda c, **k: c.identifiers.remove_account("i", "a", **k),
        "DELETE",
        "/allowed-identifiers/i/accounts/a",
        None,
    ),
    (lambda c, **k: c.accounts.revoke("a", **k), "POST", "/accounts/a/revoke", None),
]


def _sent():
    body = responses.calls[-1].request.body
    return json.loads(body) if body else None


@pytest.mark.parametrize(("call", "method", "path", "body"), OPERATIONS)
@responses.activate
def test_body_with_and_without_description(client, call, method, path, body):
    responses.add(method, f"{ADMIN_PREFIX}{path}", json={"id": "x"})
    call(client)
    assert _sent() == body
    call(client, description="INC-1234")
    assert _sent() == {**(body or {}), **DESCRIBED}


@responses.activate
def test_create_sends_only_what_is_given(client):
    responses.add("POST", f"{ADMIN_PREFIX}/eab", json={"id": "x"}, status=201)
    client.eab.create("k", "l")
    assert _sent() == {"kid": "k", "label": "l"}
    client.eab.create("k", max_accounts="unlimited", description="INC-1234")
    assert _sent() == {
        "kid": "k",
        "label": "",
        "max_accounts": "unlimited",
        **DESCRIBED,
    }


@responses.activate
def test_account_revocation_reason(client):
    responses.add("POST", f"{ADMIN_PREFIX}/accounts/a/revoke", json={"id": "a"})
    client.accounts.revoke("a", reason="retired")
    assert _sent() == {"reason": "retired"}

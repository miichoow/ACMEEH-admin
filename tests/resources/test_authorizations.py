"""Deactivation of an authorization."""

from __future__ import annotations

import json

import responses

from tests.conftest import ADMIN_PREFIX

URL = f"{ADMIN_PREFIX}/authorizations/z1/deactivate"


def test_deactivate(client, mocked_responses):
    authz = {"id": "z1", "status": "deactivated"}
    mocked_responses.add(responses.POST, URL, json=authz)
    assert client.authorizations.deactivate("z1", description="INC-1") == authz
    assert json.loads(mocked_responses.calls[0].request.body) == {
        "description": "INC-1"
    }


def test_deactivate_without_a_description(client, mocked_responses):
    mocked_responses.add(responses.POST, URL, json={})
    client.authorizations.deactivate("z1")
    assert not mocked_responses.calls[0].request.body

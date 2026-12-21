"""The API prefix works with or without slashes."""

from __future__ import annotations

import pytest

from acmeeh_admin._http import HttpSession


@pytest.mark.parametrize("prefix", ["api", "/api", "api/", "/api/"])
def test_prefix_is_normalised(prefix):
    http = HttpSession("https://acme.test", api_prefix=prefix)
    assert http._url("/users") == "https://acme.test/api/users"


@pytest.mark.parametrize("prefix", ["", "/"])
def test_empty_prefix(prefix):
    http = HttpSession("https://acme.test", api_prefix=prefix)
    assert http._url("/users") == "https://acme.test/users"

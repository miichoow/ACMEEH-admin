"""An empty body where JSON is expected raises ``AcmeehAdminError``."""

from __future__ import annotations

import pytest
import responses

from acmeeh_admin import AcmeehAdminError

API = "https://acme.test/api"


@pytest.mark.parametrize(
    ("method", "path", "call"),
    [
        (responses.GET, "/users", lambda c: c.users.list()),
        (responses.GET, "/certificates", lambda c: c.certificates.search_all()),
        (responses.POST, "/crl/rebuild", lambda c: c.crl.rebuild()),
        (responses.PATCH, "/users/u1", lambda c: c.users.update("u1", role="admin")),
        (responses.PUT, "/csr-profiles/p1", lambda c: c.profiles.update("p1", "n", {})),
    ],
)
def test_empty_body_is_an_error(client, mocked_responses, method, path, call):
    mocked_responses.add(method, f"{API}{path}", body=b"")
    with pytest.raises(AcmeehAdminError, match="not valid JSON"):
        call(client)


@pytest.mark.parametrize("status", [200, 204])
def test_delete_may_be_empty(client, mocked_responses, status):
    mocked_responses.add(responses.DELETE, f"{API}/users/u1", status=status)
    assert client.users.delete("u1") is None

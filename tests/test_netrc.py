"""The bearer token must never be replaced by ``~/.netrc`` credentials."""

from __future__ import annotations

import pytest
import responses

from acmeeh_admin import AcmeehAdminClient

BASE = "https://acme.test"


@pytest.fixture(autouse=True)
def _netrc(tmp_path, monkeypatch):
    path = tmp_path / "netrc"
    path.write_text(
        "machine acme.test login bob password netrc-secret\n"
        "machine other.test login eve password other-secret\n"
    )
    path.chmod(0o600)
    monkeypatch.setenv("NETRC", str(path))


def _sent(mocked, index=-1):
    return mocked.calls[index].request.headers.get("Authorization")


def test_token_wins_over_netrc(mocked_responses):
    mocked_responses.add(responses.GET, f"{BASE}/api/users", json=[])
    AcmeehAdminClient(BASE, token="tok").users.list()
    assert _sent(mocked_responses) == "Bearer tok"


def test_no_netrc_credentials_without_token(mocked_responses):
    mocked_responses.add(
        responses.POST, f"{BASE}/api/auth/login", json={"token": "new"}
    )
    AcmeehAdminClient(BASE).login("admin", "pw")
    assert _sent(mocked_responses) is None


def test_credentials_in_the_base_url_still_apply(mocked_responses):
    mocked_responses.add(
        responses.POST,
        "https://proxy:pw@acme.test/api/auth/login",
        json={"token": "new"},
    )
    AcmeehAdminClient("https://proxy:pw@acme.test").login("admin", "pw")
    assert _sent(mocked_responses).startswith("Basic ")


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        (f"{BASE}/api/users2", "Bearer tok"),
        ("https://other.test/api/users", None),
    ],
)
def test_redirects_never_add_netrc_credentials(mocked_responses, target, expected):
    mocked_responses.add(
        responses.GET,
        f"{BASE}/api/users",
        status=302,
        headers={"Location": target},
    )
    mocked_responses.add(responses.GET, target, json=[])
    AcmeehAdminClient(BASE, token="tok").users.list()
    assert _sent(mocked_responses) == expected

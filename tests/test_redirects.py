"""A redirect never turns a write into a GET that looks like a success."""

from __future__ import annotations

import pytest
import responses

from acmeeh_admin import AcmeehAdminClient, AcmeehAdminError
from acmeeh_admin.cli.main import cli

BASE = "http://acme.test"
TARGET = "https://acme.test"


def _redirect(rsps, method, path, status):
    rsps.add(
        method,
        f"{BASE}/api{path}",
        status=status,
        headers={"Location": f"{TARGET}/api{path}"},
    )


@pytest.mark.parametrize(
    ("status", "method", "path", "call"),
    [
        (301, "POST", "/maintenance", lambda c: c.maintenance.set_status(True)),
        (302, "POST", "/users", lambda c: c.users.create("bob", "b@example.com")),
        (303, "POST", "/audit-log/export", lambda c: c.audit.export()),
        (302, "DELETE", "/users/u1", lambda c: c.users.delete("u1")),
        (302, "PATCH", "/users/u1", lambda c: c.users.update("u1", enabled=False)),
        (302, "PUT", "/eab/e1/csr-profile/p1", lambda c: c.eab.assign_csr_profile("e1", "p1")),
    ],
)  # fmt: skip
def test_write_is_not_turned_into_a_get(mocked_responses, status, method, path, call):
    _redirect(mocked_responses, method, path, status)
    with pytest.raises(AcmeehAdminError) as exc_info:
        call(AcmeehAdminClient(BASE, token="tok"))
    assert exc_info.value.status_code == status
    assert f"{TARGET}/api{path}" in exc_info.value.detail
    assert len(mocked_responses.calls) == 1


def test_credentials_of_the_target_are_not_shown(mocked_responses):
    mocked_responses.add(
        responses.POST,
        f"{BASE}/api/maintenance",
        status=302,
        headers={"Location": "https://user:secret@acme.test/x"},
    )
    with pytest.raises(AcmeehAdminError) as exc_info:
        AcmeehAdminClient(BASE, token="tok").maintenance.set_status(True)
    assert "secret" not in exc_info.value.detail


@pytest.mark.parametrize("status", [307, 308])
def test_method_preserving_redirect_is_followed(mocked_responses, status):
    _redirect(mocked_responses, "DELETE", "/users/u1", status)
    mocked_responses.add(responses.DELETE, f"{TARGET}/api/users/u1", status=204)
    AcmeehAdminClient(BASE, token="tok").users.delete("u1")
    assert mocked_responses.calls[-1].request.method == "DELETE"


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_redirected_read_is_followed(mocked_responses, status):
    _redirect(mocked_responses, "GET", "/users", status)
    mocked_responses.add(responses.GET, f"{TARGET}/api/users", json=[{"id": "u1"}])
    assert AcmeehAdminClient(BASE, token="tok").users.list() == [{"id": "u1"}]


def test_cli_reports_the_redirect(cli_runner, mocked_responses):
    user_id = "11111111-1111-4111-8111-111111111111"
    _redirect(mocked_responses, "DELETE", f"/users/{user_id}", 302)
    result = cli_runner.invoke(
        cli, ["--server", BASE, "--token", "tok", "users", "delete", user_id, "--yes"]
    )
    assert result.exit_code == 1
    assert "User deleted" not in result.output
    assert "Error [302]" in result.output


@pytest.fixture
def cli_runner(tmp_path, monkeypatch):
    from click.testing import CliRunner

    monkeypatch.setattr("acmeeh_admin.cli.config.CONFIG_PATH", tmp_path / "c.json")
    return CliRunner()

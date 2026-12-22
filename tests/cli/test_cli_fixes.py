"""Regression tests for CLI behaviour fixed after auditing against ACMEEH v2.4.1."""

from __future__ import annotations

import json
import os
import stat
import sys
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from acmeeh_admin.cli import config
from acmeeh_admin.cli.main import cli
from acmeeh_admin.exceptions import AcmeehAuthenticationError


# ---------------------------------------------------------------- JSON arguments
class TestJsonArguments:
    @pytest.mark.parametrize(
        "args",
        [
            ("certificates", "bulk-revoke", "{not json"),
            ("profiles", "create", "p", "{bad"),
            ("profiles", "update", "id-1", "p", "{bad"),
        ],
    )
    def test_invalid_json_is_a_usage_error_not_a_traceback(
        self, invoke, mock_client, args
    ):
        result = invoke(*args)
        assert result.exit_code == 2
        assert "invalid JSON" in result.output
        assert "Traceback" not in result.output
        assert not mock_client.method_calls

    @pytest.mark.parametrize(
        "args",
        [
            ("certificates", "bulk-revoke", "[1, 2]"),
            ("profiles", "create", "p", '"text"'),
            ("profiles", "update", "id-1", "p", "42"),
        ],
    )
    def test_non_object_json_is_rejected(self, invoke, mock_client, args):
        result = invoke(*args)
        assert result.exit_code == 2
        assert "must be a JSON object" in result.output
        assert not mock_client.method_calls


# ---------------------------------------------------------------- certificates
class TestCertificates:
    def test_bulk_revoke_passes_the_previewed_count(self, invoke, mock_client):
        mock_client.certificates.bulk_revoke.side_effect = [
            {"dry_run": True, "matching_certificates": 101},
            {"revoked": 101},
        ]
        result = invoke(
            "certificates",
            "bulk-revoke",
            '{"account_id": "a"}',
            "--reason",
            "4",
            "--yes",
        )
        assert result.exit_code == 0
        mock_client.certificates.bulk_revoke.assert_called_with(
            {"account_id": "a"}, reason=4, dry_run=False, confirm_count=101
        )

    def test_search_fingerprint(self, invoke, mock_client):
        mock_client.certificates.search.return_value = []
        result = invoke("certificates", "search", "--fingerprint", "ab12")
        assert result.exit_code == 0
        assert mock_client.certificates.search.call_args.kwargs["fingerprint"] == "ab12"

    @pytest.mark.parametrize("status", ["active", "revoked", "expired"])
    def test_search_status_choices(self, invoke, mock_client, status):
        mock_client.certificates.search.return_value = []
        assert invoke("certificates", "search", "--status", status).exit_code == 0

    def test_search_rejects_unknown_status(self, invoke, mock_client):
        result = invoke("certificates", "search", "--status", "bogus")
        assert result.exit_code == 2
        mock_client.certificates.search.assert_not_called()

    def test_search_all(self, invoke, mock_client):
        mock_client.certificates.search_all.return_value = []
        result = invoke(
            "certificates", "search", "--all", "--limit", "50", "--domain", "a.b"
        )
        assert result.exit_code == 0
        mock_client.certificates.search.assert_not_called()
        kwargs = mock_client.certificates.search_all.call_args.kwargs
        assert kwargs["limit"] == 50
        assert kwargs["domain"] == "a.b"
        assert "offset" not in kwargs

    def test_search_all_rejects_offset(self, invoke, mock_client):
        result = invoke("certificates", "search", "--all", "--offset", "5")
        assert result.exit_code == 2
        mock_client.certificates.search_all.assert_not_called()


# ---------------------------------------------------------------- --all flags
class TestFetchAll:
    def test_accounts_all(self, invoke, mock_client):
        mock_client.accounts.list_all.return_value = []
        result = invoke("accounts", "list", "--all", "--status", "valid", "--eab-only")
        assert result.exit_code == 0
        mock_client.accounts.list.assert_not_called()
        kwargs = mock_client.accounts.list_all.call_args.kwargs
        assert kwargs["status"] == "valid"
        assert kwargs["eab_only"] is True
        assert "offset" not in kwargs

    def test_accounts_all_rejects_offset(self, invoke, mock_client):
        assert invoke("accounts", "list", "--all", "--offset", "1").exit_code == 2

    def test_notifications_all(self, invoke, mock_client):
        mock_client.notifications.list_all.return_value = []
        result = invoke("notifications", "list", "--all", "--status", "failed")
        assert result.exit_code == 0
        mock_client.notifications.list.assert_not_called()
        mock_client.notifications.list_all.assert_called_once_with(
            status="failed", limit=None
        )

    def test_notifications_all_rejects_offset(self, invoke, mock_client):
        assert invoke("notifications", "list", "--all", "--offset", "1").exit_code == 2

    def test_audit_all(self, invoke, mock_client):
        mock_client.audit.list_all.return_value = []
        result = invoke("audit", "list", "--all", "--limit", "10", "--action", "login")
        assert result.exit_code == 0
        mock_client.audit.list.assert_not_called()
        mock_client.audit.list_all.assert_called_once_with(limit=10, action="login")

    def test_audit_all_rejects_cursor(self, invoke, mock_client):
        assert invoke("audit", "list", "--all", "--cursor", "c").exit_code == 2

    def test_audit_single_page_unchanged(self, invoke, mock_client):
        mock_client.audit.list_page.return_value = ([], None)
        assert invoke("audit", "list", "--limit", "3").exit_code == 0
        mock_client.audit.list_page.assert_called_once_with(
            limit=3, cursor=None, action=None, user_id=None, since=None, until=None
        )


# ---------------------------------------------------------------- users / eab / profiles
class TestSmallFixes:
    def test_users_update_without_options_is_refused_locally(self, invoke, mock_client):
        result = invoke("users", "update", "uid")
        assert result.exit_code == 2
        assert "Nothing to update" in result.output
        mock_client.users.update.assert_not_called()

    def test_eab_get_profile_none_table(self, invoke, mock_client):
        mock_client.eab.get_csr_profile.return_value = None
        result = invoke("eab", "get-profile", "e1")
        assert result.exit_code == 0
        assert "No CSR profile assigned." in result.output
        assert "None" not in result.output

    def test_eab_get_profile_none_json(self, runner, mock_client):
        mock_client.eab.get_csr_profile.return_value = None
        with patch(
            "acmeeh_admin.cli._helpers.AcmeehAdminClient", return_value=mock_client
        ):
            result = runner.invoke(
                cli,
                [
                    "--server",
                    "https://t",
                    "--token",
                    "x",
                    "--format",
                    "json",
                    "eab",
                    "get-profile",
                    "e1",
                ],
            )
        assert result.exit_code == 0
        assert json.loads(result.output) is None

    def test_profiles_get_for_account_none_json(self, runner, mock_client):
        mock_client.profiles.get_for_account.return_value = None
        with patch(
            "acmeeh_admin.cli._helpers.AcmeehAdminClient", return_value=mock_client
        ):
            result = runner.invoke(
                cli,
                [
                    "--server",
                    "https://t",
                    "--token",
                    "x",
                    "--format",
                    "json",
                    "profiles",
                    "get-for-account",
                    "a1",
                ],
            )
        assert result.exit_code == 0
        assert json.loads(result.output) is None


# ---------------------------------------------------------------- login / logout / reset-password
def _login(runner, *, env=None, extra_args=()):
    cls = MagicMock()
    cls.return_value.login.return_value = {
        "token": "new",
        "user": {"username": "admin"},
    }
    with patch("acmeeh_admin.cli.auth.AcmeehAdminClient", cls):
        result = runner.invoke(
            cli,
            ["--server", "https://t", *extra_args, "login"],
            input="admin\nsecret\n",
            env=env,
        )
    return result, cls


class TestLoginVerifySsl:
    def test_default_verifies(self, runner):
        result, cls = _login(runner)
        assert result.exit_code == 0
        assert cls.call_args.kwargs["verify_ssl"] is True
        assert config.load_config()["verify_ssl"] is True

    def test_env_var_is_honoured_and_saved(self, runner):
        result, cls = _login(runner, env={"ACMEEH_ADMIN_VERIFY_SSL": "0"})
        assert result.exit_code == 0
        assert cls.call_args.kwargs["verify_ssl"] is False
        assert config.load_config()["verify_ssl"] is False

    def test_flag_wins_over_env(self, runner):
        result, cls = _login(
            runner, env={"ACMEEH_ADMIN_VERIFY_SSL": "1"}, extra_args=["--no-verify-ssl"]
        )
        assert result.exit_code == 0
        assert cls.call_args.kwargs["verify_ssl"] is False
        assert config.load_config()["verify_ssl"] is False

    def test_saved_config_is_honoured(self, runner):
        config.save_config({"verify_ssl": False})
        result, cls = _login(runner)
        assert result.exit_code == 0
        assert cls.call_args.kwargs["verify_ssl"] is False
        assert config.load_config()["verify_ssl"] is False


class TestLogout:
    def _run(self, runner, mock_client, token="tok"):
        mock_client.token = token
        with patch(
            "acmeeh_admin.cli._helpers.AcmeehAdminClient", return_value=mock_client
        ):
            return runner.invoke(
                cli, ["--server", "https://t", "--token", token, "logout"]
            )

    def test_other_token_keeps_the_saved_one(self, runner, mock_client):
        config.save_config({"token": "saved", "server_url": "https://t"})
        result = self._run(runner, mock_client, token="other")
        assert result.exit_code == 0
        assert "Logged out." in result.output
        assert "saved token was not the one used" in result.output
        assert config.load_config()["token"] == "saved"

    def test_success_clears_token(self, runner, mock_client):
        config.save_config({"token": "tok", "server_url": "https://t"})
        result = self._run(runner, mock_client)
        assert result.exit_code == 0
        assert "Logged out." in result.output
        assert "token" not in config.load_config()

    def test_already_invalid_token_is_still_cleared(self, runner, mock_client):
        config.save_config({"token": "tok"})
        mock_client.logout.side_effect = AcmeehAuthenticationError(
            status_code=401, detail="Token invalidated by password change"
        )
        result = self._run(runner, mock_client)
        assert result.exit_code == 0
        assert "already invalid" in result.output
        assert "token" not in config.load_config()

    def test_forbidden_is_a_real_error_and_keeps_token(self, runner, mock_client):
        config.save_config({"token": "tok"})
        mock_client.logout.side_effect = AcmeehAuthenticationError(
            status_code=403, detail="no"
        )
        result = self._run(runner, mock_client)
        assert result.exit_code == 1
        assert config.load_config()["token"] == "tok"


class TestResetPassword:
    def _run(self, runner, mock_client):
        mock_client.users.reset_password.return_value = {
            "username": "admin",
            "password": "pw",
        }
        with patch(
            "acmeeh_admin.cli._helpers.AcmeehAdminClient", return_value=mock_client
        ):
            return runner.invoke(
                cli,
                ["--server", "https://t", "--token", "tok", "users", "reset-password"],
            )

    def test_clears_saved_token_and_warns(self, runner, mock_client):
        mock_client.token = "tok"
        config.save_config({"token": "tok", "server_url": "https://t"})
        result = self._run(runner, mock_client)
        assert result.exit_code == 0
        assert "pw" in result.output
        assert "all tokens were invalidated" in result.output.lower()
        saved = config.load_config()
        assert "token" not in saved
        assert saved["server_url"] == "https://t"

    def test_keeps_an_unrelated_saved_token(self, runner, mock_client):
        mock_client.token = "other"
        config.save_config({"token": "tok"})
        result = self._run(runner, mock_client)
        assert result.exit_code == 0
        assert config.load_config()["token"] == "tok"


# ---------------------------------------------------------------- config file permissions
@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions")
class TestConfigPermissions:
    def test_new_file_is_private(self):
        config.save_config({"token": "secret"})
        assert stat.S_IMODE(os.stat(config.CONFIG_PATH).st_mode) == 0o600

    def test_existing_world_readable_file_is_tightened(self):
        config.CONFIG_PATH.write_text("{}")
        os.chmod(config.CONFIG_PATH, 0o644)
        config.save_config({"token": "secret"})
        assert stat.S_IMODE(os.stat(config.CONFIG_PATH).st_mode) == 0o600


class TestConfigRoundTrip:
    def test_round_trip(self):
        config.save_config({"token": "t", "n": 1})
        assert config.load_config() == {"token": "t", "n": 1}

    def test_overwrite_truncates(self):
        config.save_config({"a": "x" * 500})
        config.save_config({"b": 1})
        assert config.load_config() == {"b": 1}

    def test_runner_fixture_is_isolated(self):
        assert CliRunner() is not None
        assert (
            "pytest" in str(config.CONFIG_PATH)
            or "tmp" in str(config.CONFIG_PATH).lower()
        )

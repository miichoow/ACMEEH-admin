"""Filters accept names and send the matching IDs."""

from __future__ import annotations

from acmeeh_admin import AcmeehLookupError

FILTER = '{"account_id": "web", "domain": "a.lu"}'


def test_audit_user_filter(invoke, named):
    named.audit.list_page.return_value = ([], None)
    named.audit.export.return_value = []
    assert invoke("audit", "list", "--user-id", "dupont").exit_code == 0
    assert named.audit.list_page.call_args.kwargs["user_id"] == "user-id"
    assert invoke("audit", "export", "--user-id", "dupont").exit_code == 0
    assert named.audit.export.call_args.kwargs["user_id"] == "user-id"


def test_certificates_account_filter(invoke, named):
    named.certificates.search.return_value = []
    result = invoke("certificates", "search", "--account-id", "web")
    assert result.exit_code == 0
    assert named.certificates.search.call_args.kwargs["account_id"] == "account-id"


def test_filters_left_out_are_not_resolved(invoke, named):
    named.audit.list_page.return_value = ([], None)
    named.certificates.search.return_value = []
    invoke("audit", "list")
    invoke("certificates", "search")
    named.resolve.user.assert_not_called()
    named.resolve.account.assert_not_called()


def test_bulk_revoke_uses_the_same_id_for_preview_and_revocation(invoke, named):
    named.certificates.bulk_revoke.side_effect = [
        {"matching_certificates": 1},
        {"revoked": 1, "total_matched": 1, "errors": []},
    ]
    result = invoke("certificates", "bulk-revoke", FILTER, "--yes")
    assert result.exit_code == 0
    filters = [c.args[0] for c in named.certificates.bulk_revoke.call_args_list]
    assert filters == [{"account_id": "account-id", "domain": "a.lu"}] * 2


def test_bulk_revoke_stops_when_the_account_is_ambiguous(invoke, named):
    named.resolve.account.side_effect = AcmeehLookupError("Several ACME accounts")
    result = invoke("certificates", "bulk-revoke", FILTER, "--yes")
    assert result.exit_code == 1
    assert "Error: Several ACME accounts" in result.output
    named.certificates.bulk_revoke.assert_not_called()

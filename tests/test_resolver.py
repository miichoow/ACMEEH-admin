"""Names (kid, domain, username...) are turned into IDs by exact match."""

from __future__ import annotations

from uuid import UUID

import pytest
import responses
from responses import matchers

from acmeeh_admin import (
    AcmeehAdminError,
    AcmeehInvalidArgumentError,
    AcmeehLookupError,
)
from tests.conftest import ADMIN_PREFIX

ID1 = "11111111-1111-4111-8111-111111111111"
ID2 = "22222222-2222-4222-8222-222222222222"
THUMBPRINT = "NzbLsXh8uDCcd-6MNwXF4W_7noWXFZAfHkxZsRGC9Xs"
KINDS = ("eab", "identifier", "profile", "user", "account")


def account(id_, kid=None, thumbprint="t", status="valid"):
    return {
        "id": id_,
        "eab_kid": kid,
        "jwk_thumbprint": thumbprint,
        "status": status,
        "created_at": "2026-01-01T00:00:00+00:00",
    }


@pytest.mark.parametrize("kind", KINDS)
def test_uuid_is_returned_without_a_request(client, mocked_responses, kind):
    assert getattr(client.resolve, kind)(ID1) == ID1
    assert len(mocked_responses.calls) == 0


@pytest.mark.parametrize("kind", KINDS)
def test_empty_value_is_refused_without_a_request(client, mocked_responses, kind):
    with pytest.raises(AcmeehInvalidArgumentError):
        getattr(client.resolve, kind)("")
    assert len(mocked_responses.calls) == 0


@pytest.mark.parametrize(
    ("kind", "path", "field"),
    [
        ("eab", "/eab", "kid"),
        ("profile", "/csr-profiles", "name"),
        ("user", "/users", "username"),
    ],
)
def test_name_is_matched_exactly(client, mocked_responses, kind, path, field):
    mocked_responses.add(
        responses.GET,
        ADMIN_PREFIX + path,
        json=[{"id": ID1, field: "web-01"}, {"id": ID2, field: "web"}],
    )
    resolve = getattr(client.resolve, kind)
    assert resolve("web") == ID2
    for wrong in ("we", "WEB", "web "):
        with pytest.raises(AcmeehLookupError, match="No .* matches"):
            resolve(wrong)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("example.com", ID1),
        ("dns:Example.COM.", ID1),
        ("*.bücher.example", ID2),
        ("2001:DB8:0::1", "v6"),
        ("ip:2001:db8::1", "v6"),
        ("10.0.0.1", "v4"),
    ],
)
def test_identifier_is_normalized_like_the_server(
    client, mocked_responses, value, expected
):
    rows = [
        (ID1, "dns", "example.com"),
        (ID2, "dns", "*.xn--bcher-kva.example"),
        ("v6", "ip", "2001:db8::1"),
        ("v4", "ip", "10.0.0.1"),
    ]
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/allowed-identifiers",
        json=[
            {"id": i, "identifier_type": t, "identifier_value": v} for i, t, v in rows
        ],
    )
    assert client.resolve.identifier(value) == expected


def test_wildcard_and_base_domain_are_distinct(client, mocked_responses):
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/allowed-identifiers",
        json=[
            {
                "id": ID1,
                "identifier_type": "dns",
                "identifier_value": "*.example.com",
            }
        ],
    )
    with pytest.raises(AcmeehLookupError):
        client.resolve.identifier("example.com")


@pytest.mark.parametrize("value", ["ip:example.com", "dns:bü\u2028cher.example"])
def test_malformed_identifier_is_refused(client, mocked_responses, value):
    add_identifiers(mocked_responses, (ID1, "dns", "example.com"))
    with pytest.raises(AcmeehLookupError, match="is not"):
        client.resolve.identifier(value)


def add_accounts(rsps, rows, **query):
    rsps.add(
        responses.GET,
        f"{ADMIN_PREFIX}/accounts",
        json=rows,
        match=[matchers.query_param_matcher(query)],
    )


def test_account_by_kid(client, mocked_responses):
    add_accounts(mocked_responses, [account(ID1, "web")], eab_kid="web")
    assert client.resolve.account("web") == ID1


def test_account_by_kid_ignores_rows_of_another_kid(client, mocked_responses):
    add_accounts(mocked_responses, [account(ID1, "other")], eab_kid="web")
    with pytest.raises(AcmeehLookupError, match="No ACME account"):
        client.resolve.account("web")


def test_kid_with_several_accounts_is_refused_and_lists_them(client, mocked_responses):
    rows = [account(ID1, "web"), account(ID2, "web", status="revoked")]
    add_accounts(mocked_responses, rows, eab_kid="web")
    with pytest.raises(AcmeehLookupError) as exc:
        client.resolve.account("web")
    text = str(exc.value)
    assert f"{ID1}  valid  2026-01-01" in text
    assert f"{ID2}  revoked  2026-01-01" in text


def test_account_by_thumbprint_reads_every_page(client, mocked_responses):
    add_accounts(mocked_responses, [], eab_kid=THUMBPRINT)
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/accounts",
        json=[account(ID1)],
        headers={"Link": f'<{ADMIN_PREFIX}/accounts?limit=1&offset=1>;rel="next"'},
        match=[matchers.query_param_matcher({"limit": "1000"})],
    )
    add_accounts(
        mocked_responses,
        [account(ID2, thumbprint=THUMBPRINT)],
        limit="1",
        offset="1",
    )
    assert client.resolve.account(THUMBPRINT) == ID2


def test_kid_equal_to_another_accounts_thumbprint_is_refused(client, mocked_responses):
    first, second = account(ID1, THUMBPRINT), account(ID2, thumbprint=THUMBPRINT)
    add_accounts(mocked_responses, [first], eab_kid=THUMBPRINT)
    add_accounts(mocked_responses, [first, second], limit="1000")
    with pytest.raises(AcmeehLookupError, match="Several ACME accounts"):
        client.resolve.account(THUMBPRINT)


@pytest.mark.parametrize(
    "form", [ID1.replace("-", ""), f"{{{ID1}}}", f"urn:uuid:{ID1}"]
)
def test_other_uuid_forms_are_accepted_when_no_name_matches(
    client, mocked_responses, form
):
    mocked_responses.add(responses.GET, f"{ADMIN_PREFIX}/users", json=[])
    add_accounts(mocked_responses, [], eab_kid=form)
    assert client.resolve.user(form) == ID1
    assert client.resolve.account(form) == ID1


def test_a_name_wins_over_a_uuid_without_hyphens(client, mocked_responses):
    kid = ID1.replace("-", "")
    mocked_responses.add(
        responses.GET, f"{ADMIN_PREFIX}/eab", json=[{"id": ID2, "kid": kid}]
    )
    assert client.resolve.eab(kid) == ID2


@pytest.mark.parametrize("kind", KINDS)
def test_uuid_object_is_accepted(client, mocked_responses, kind):
    assert getattr(client.resolve, kind)(UUID(ID1)) == ID1
    assert len(mocked_responses.calls) == 0


@pytest.mark.parametrize("kind", KINDS)
def test_empty_value_has_a_clear_message(client, kind):
    with pytest.raises(AcmeehInvalidArgumentError, match="must not be empty"):
        getattr(client.resolve, kind)("")


def add_identifiers(rsps, *rows):
    rsps.add(
        responses.GET,
        f"{ADMIN_PREFIX}/allowed-identifiers",
        json=[
            {"id": i, "identifier_type": t, "identifier_value": v} for i, t, v in rows
        ],
    )


@pytest.mark.parametrize(
    ("kind", "stored", "other_form"),
    [
        ("ip", "2001:DB8:0::7", "2001:db8::7"),
        ("dns", "bücher.example", "xn--bcher-kva.example"),
        ("dns", "dot.example.", "dot.example"),
    ],
)
def test_identifier_stored_unnormalized_by_an_old_server_is_found(
    client, mocked_responses, kind, stored, other_form
):
    add_identifiers(mocked_responses, (ID1, kind, stored))
    for value in (stored, f"{kind}:{stored}", other_form):
        assert client.resolve.identifier(value) == ID1


@pytest.mark.parametrize("stored", ["srv_é.example", "☃.example", "ab--é.example"])
def test_invalid_domain_stored_by_an_old_server_is_found(
    client, mocked_responses, stored
):
    add_identifiers(mocked_responses, (ID1, "dns", stored), (ID2, "dns", "example.com"))
    assert client.resolve.identifier(stored) == ID1
    assert client.resolve.identifier(f"dns:{stored}") == ID1
    with pytest.raises(AcmeehLookupError, match="is not an IP address"):
        client.resolve.identifier(f"ip:{stored}")


def test_exact_identifier_wins_over_an_equivalent_one(client, mocked_responses):
    add_identifiers(
        mocked_responses, (ID1, "ip", "2001:DB8:0::7"), (ID2, "ip", "2001:db8::7")
    )
    assert client.resolve.identifier("2001:DB8:0::7") == ID1
    assert client.resolve.identifier("2001:db8::7") == ID2
    with pytest.raises(AcmeehLookupError, match="Several allowed identifiers"):
        client.resolve.identifier("2001:DB8::7")


def test_ip_stored_as_a_domain_by_an_old_server_is_found(client, mocked_responses):
    add_identifiers(mocked_responses, (ID1, "dns", "10.0.0.1"))
    assert client.resolve.identifier("10.0.0.1") == ID1
    assert client.resolve.identifier("dns:10.0.0.1") == ID1
    with pytest.raises(AcmeehLookupError):
        client.resolve.identifier("ip:10.0.0.1")


def test_stored_value_that_cannot_be_normalized_is_skipped(client, mocked_responses):
    add_identifiers(
        mocked_responses,
        (ID1, "dns", "b\u2028ü.example"),
        (ID1, "ip", "not-an-ip"),
        (ID2, "dns", "dot.example."),
    )
    assert client.resolve.identifier("dot.example") == ID2


def test_long_list_of_accounts_is_cut(client, mocked_responses):
    ids = [f"{n:08d}-1111-4111-8111-111111111111" for n in range(25)]
    add_accounts(mocked_responses, [account(i, "web") for i in ids], eab_kid="web")
    with pytest.raises(AcmeehLookupError) as exc:
        client.resolve.account("web")
    text = str(exc.value)
    assert ids[9] in text
    assert ids[10] not in text
    assert "15 more" in text
    assert "accounts list --all --eab-kid" in text


def test_ten_accounts_are_all_listed(client, mocked_responses):
    ids = [f"{n:08d}-1111-4111-8111-111111111111" for n in range(10)]
    add_accounts(mocked_responses, [account(i, "web") for i in ids], eab_kid="web")
    with pytest.raises(AcmeehLookupError) as exc:
        client.resolve.account("web")
    assert ids[9] in str(exc.value)
    assert "more" not in str(exc.value)


def test_default_page_size_is_used_when_the_server_refuses_large_pages(
    client, mocked_responses
):
    add_accounts(mocked_responses, [], eab_kid=THUMBPRINT)
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/accounts",
        status=400,
        json={"detail": "'limit' must not exceed 50"},
        match=[matchers.query_param_matcher({"limit": "1000"})],
    )
    add_accounts(mocked_responses, [account(ID2, thumbprint=THUMBPRINT)])
    assert client.resolve.account(THUMBPRINT) == ID2


def test_other_errors_while_reading_accounts_are_raised(client, mocked_responses):
    add_accounts(mocked_responses, [], eab_kid=THUMBPRINT)
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/accounts",
        status=500,
        json={"detail": "down"},
        match=[matchers.query_param_matcher({"limit": "1000"})],
    )
    with pytest.raises(AcmeehAdminError, match="down"):
        client.resolve.account(THUMBPRINT)


@pytest.mark.parametrize("kind", KINDS)
def test_uppercase_uuid_is_an_id(client, mocked_responses, kind):
    value = "ABCDEF12-ABCD-4ABC-8ABC-ABCDEF123456"
    assert getattr(client.resolve, kind)(value) == value
    assert len(mocked_responses.calls) == 0


def test_same_value_with_two_types_is_told_apart(client, mocked_responses):
    add_identifiers(mocked_responses, (ID1, "dns", "10.0.0.1"), (ID2, "ip", "10.0.0.1"))
    assert client.resolve.identifier("10.0.0.1") == ID2
    assert client.resolve.identifier("ip:10.0.0.1") == ID2
    assert client.resolve.identifier("dns:10.0.0.1") == ID1


@pytest.mark.parametrize("value", ["ｅxample.com", "example。com"])
def test_unicode_domain_is_mapped_like_the_server(client, mocked_responses, value):
    add_identifiers(mocked_responses, (ID1, "dns", "example.com"))
    assert client.resolve.identifier(value) == ID1


def test_eab_asks_for_its_kid_only(client, mocked_responses):
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/eab",
        json=[{"id": ID1, "kid": "web"}],
        match=[matchers.query_param_matcher({"kid": "web"})],
    )
    assert client.resolve.eab("web") == ID1


def add_filtered(rsps, row, status=200, **query):
    id_, kind, value = row
    rsps.add(
        responses.GET,
        f"{ADMIN_PREFIX}/allowed-identifiers",
        status=status,
        json=[{"id": id_, "identifier_type": kind, "identifier_value": value}],
        match=[matchers.query_param_matcher(query)],
    )


def test_identifier_is_asked_for_alone(client, mocked_responses):
    row = (ID1, "dns", "example.com")
    add_filtered(mocked_responses, row, type="dns", value="example.com")
    assert client.resolve.identifier("dns:example.com") == ID1
    assert len(mocked_responses.calls) == 1


def test_equivalent_identifier_does_not_hide_the_exact_one(client, mocked_responses):
    """A server that normalizes the filter may answer with the other entry only."""
    typed, normalized = (ID1, "ip", "2001:DB8:0::7"), (ID2, "ip", "2001:db8::7")
    add_filtered(mocked_responses, normalized, type="ip", value="2001:DB8:0::7")
    mocked_responses.add(
        responses.GET,
        f"{ADMIN_PREFIX}/allowed-identifiers",
        json=[
            {"id": i, "identifier_type": t, "identifier_value": v}
            for i, t, v in (typed, normalized)
        ],
        match=[matchers.query_param_matcher({})],
    )
    assert client.resolve.identifier("2001:DB8:0::7") == ID1


def test_identifier_refused_by_the_filter_is_looked_up_in_the_list(
    client, mocked_responses
):
    row = (ID1, "dns", "example.com")
    add_filtered(mocked_responses, row, 400, type="dns", value="Example.com")
    add_filtered(mocked_responses, row)
    assert client.resolve.identifier("Example.com") == ID1


def test_other_errors_while_reading_an_identifier_are_raised(client, mocked_responses):
    row = (ID1, "dns", "example.com")
    add_filtered(mocked_responses, row, 500, type="dns", value="example.com")
    with pytest.raises(AcmeehAdminError):
        client.resolve.identifier("example.com")

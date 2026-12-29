"""Identifiers, serials and fingerprints must never change the endpoint that is called."""

from __future__ import annotations

import pytest
import responses

from acmeeh_admin import AcmeehAdminClient, AcmeehInvalidArgumentError
from acmeeh_admin._http import quote_segment
from tests.conftest import ADMIN_PREFIX


class TestQuoteSegment:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("abc-123", "abc-123"),
            ("01:AB:CD:EF", "01%3AAB%3ACD%3AEF"),
            ("../users/42", "..%2Fusers%2F42"),
            ("a/b", "a%2Fb"),
            ("a?x=1", "a%3Fx%3D1"),
            ("a#frag", "a%23frag"),
            ("100%", "100%25"),
            ("a b", "a%20b"),
        ],
    )
    def test_encodes_reserved_characters(self, value, expected):
        assert quote_segment(value) == expected

    @pytest.mark.parametrize("value", ["", ".", ".."])
    def test_refuses_empty_and_dot_segments(self, value):
        with pytest.raises(AcmeehInvalidArgumentError):
            quote_segment(value)

    def test_accepts_non_string_values(self):
        assert quote_segment(42) == "42"


class TestResourcesQuoteIdentifiers:
    def test_delete_cannot_be_redirected_to_another_endpoint(
        self, client, mocked_responses
    ):
        mocked_responses.add(
            responses.DELETE,
            f"{ADMIN_PREFIX}/allowed-identifiers/..%2Fusers%2Fvictim",
            status=204,
        )
        client.identifiers.delete("../users/victim")
        assert (
            mocked_responses.calls[0].request.url
            == f"{ADMIN_PREFIX}/allowed-identifiers/..%2Fusers%2Fvictim"
        )

    def test_get_by_serial_cannot_be_redirected(self, client, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{ADMIN_PREFIX}/certificates/..%2Fusers",
            json={"serial_number": "x"},
        )
        client.certificates.get_by_serial("../users")
        assert mocked_responses.calls[0].request.url.endswith(
            "/certificates/..%2Fusers"
        )

    def test_serial_with_colons_is_encoded(self, client, mocked_responses):
        mocked_responses.add(
            responses.GET,
            f"{ADMIN_PREFIX}/certificates/01%3AAB",
            json={"serial_number": "01:AB"},
        )
        assert client.certificates.get_by_serial("01:AB")["serial_number"] == "01:AB"

    def test_query_characters_do_not_leak_into_the_query_string(
        self, client, mocked_responses
    ):
        mocked_responses.add(
            responses.GET,
            f"{ADMIN_PREFIX}/certificates/2%3Fx%3D1",
            json={},
        )
        client.certificates.get_by_serial("2?x=1")
        assert "?" not in mocked_responses.calls[0].request.url

    @pytest.mark.parametrize(
        "call",
        [
            lambda c: c.users.get(".."),
            lambda c: c.users.update("", enabled=True),
            lambda c: c.users.delete("."),
            lambda c: c.users.revoke_sessions(".."),
            lambda c: c.lockouts.clear(".."),
            lambda c: c.accounts.get(".."),
            lambda c: c.orders.get(".."),
            lambda c: c.eab.get(".."),
            lambda c: c.eab.add_identifier("..", "x"),
            lambda c: c.eab.unassign_csr_profile("x", ".."),
            lambda c: c.identifiers.add_account("x", ".."),
            lambda c: c.profiles.assign_account("..", "x"),
            lambda c: c.profiles.get_for_account(".."),
            lambda c: c.certificates.get_by_fingerprint(".."),
            lambda c: c.certificates.get_pem(".."),
            lambda c: c.notifications.retry_one(".."),
        ],
    )
    def test_dot_segments_are_refused_without_a_request(self, call):
        client = AcmeehAdminClient("https://acme.test", token="t")
        with (
            responses.RequestsMock() as rsps,
            pytest.raises(AcmeehInvalidArgumentError),
        ):
            call(client)
        assert len(rsps.calls) == 0

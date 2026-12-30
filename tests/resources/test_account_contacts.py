"""Replacement of the contacts of an account."""

from __future__ import annotations

import pytest
import responses
from responses import matchers

from tests.conftest import ADMIN_PREFIX


@pytest.mark.parametrize("contacts", [["mailto:ops@example.com"], []])
@pytest.mark.parametrize("extra", [{}, {"description": "INC-1"}])
def test_set_contacts(client, mocked_responses, contacts, extra):
    mocked_responses.add(
        responses.PUT,
        f"{ADMIN_PREFIX}/accounts/a1/contacts",
        json={"id": "a1", "contacts": contacts},
        match=[matchers.json_params_matcher({"contacts": contacts, **extra})],
    )
    result = client.accounts.set_contacts("a1", contacts, **extra)
    assert result == {"id": "a1", "contacts": contacts}

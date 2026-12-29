"""Change of the label of an EAB credential."""

from __future__ import annotations

import pytest
import responses
from responses import matchers

from tests.conftest import ADMIN_PREFIX


@pytest.mark.parametrize(
    ("label", "extra"), [("Web cluster", {}), ("", {"description": "INC-1"})]
)
def test_set_label_sends_nothing_else(client, mocked_responses, label, extra):
    mocked_responses.add(
        responses.PATCH,
        f"{ADMIN_PREFIX}/eab/e1",
        json={"id": "e1", "label": label},
        match=[matchers.json_params_matcher({"label": label, **extra})],
    )
    assert client.eab.set_label("e1", label, **extra)["label"] == label

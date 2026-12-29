"""CLI: eab set-label."""

from __future__ import annotations

import pytest


@pytest.mark.parametrize("label", ["Web cluster", ""])
def test_set_label_resolves_the_kid(invoke, named, label):
    named.eab.set_label.return_value = {"kid": "web", "label": label}
    result = invoke("eab", "set-label", "web", label)
    assert result.exit_code == 0
    named.resolve.eab.assert_called_once_with("web")
    named.eab.set_label.assert_called_once_with("eab-id", label)


def test_the_label_is_required(invoke, named):
    assert invoke("eab", "set-label", "web").exit_code == 2
    named.eab.set_label.assert_not_called()

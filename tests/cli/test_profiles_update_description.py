"""`profiles update` must not wipe the description when --description is omitted."""

from __future__ import annotations


def test_keeps_the_current_description(invoke, mock_client):
    mock_client.profiles.get.return_value = {"description": "EC only"}
    mock_client.profiles.update.return_value = {"id": "p"}
    assert invoke("profiles", "update", "p", "n", '{"reuse_key": true}').exit_code == 0
    mock_client.profiles.update.assert_called_once_with(
        "p", "n", {"reuse_key": True}, "EC only"
    )


def test_explicit_description_skips_the_lookup(invoke, mock_client):
    mock_client.profiles.update.return_value = {"id": "p"}
    result = invoke("profiles", "update", "p", "n", "{}", "--description", "new text")
    assert result.exit_code == 0
    mock_client.profiles.get.assert_not_called()
    mock_client.profiles.update.assert_called_once_with("p", "n", {}, "new text")


def test_explicit_empty_description_clears_it(invoke, mock_client):
    mock_client.profiles.update.return_value = {"id": "p"}
    result = invoke("profiles", "update", "p", "n", "{}", "--description", "")
    assert result.exit_code == 0
    mock_client.profiles.update.assert_called_once_with("p", "n", {}, "")


def test_no_stored_description_sends_an_empty_string(invoke, mock_client):
    mock_client.profiles.get.return_value = {"description": None}
    mock_client.profiles.update.return_value = {"id": "p"}
    invoke("profiles", "update", "p", "n", "{}")
    mock_client.profiles.update.assert_called_once_with("p", "n", {}, "")

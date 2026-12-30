"""CLI: certificates export."""

from __future__ import annotations

import pytest

from acmeeh_admin import AcmeehAdminError, AcmeehConnectionError


@pytest.fixture(autouse=True)
def _export(named):
    named.certificates.export.side_effect = lambda file, **kw: file.write(
        b"\xc3\xa9\r\n"
    )


def test_stdout_gets_the_bytes_of_the_server(invoke, named):
    result = invoke("certificates", "export", "--account-id", "web", "--domain", "a.b")
    assert result.exit_code == 0
    assert result.stdout_bytes == b"\xc3\xa9\r\n"
    kwargs = named.certificates.export.call_args.kwargs
    assert kwargs == {"format": "ndjson", "account_id": "account-id", "domain": "a.b"}


def test_file(invoke, named, tmp_path):
    path = tmp_path / "out.csv"
    result = invoke("certificates", "export", "--as", "csv", "-o", str(path))
    assert result.exit_code == 0
    assert path.read_bytes() == b"\xc3\xa9\r\n"
    assert named.certificates.export.call_args.kwargs == {"format": "csv"}


def test_an_interrupted_export_says_that_the_file_is_incomplete(
    invoke, named, tmp_path
):
    named.certificates.export.side_effect = AcmeehConnectionError("interrupted")
    path = tmp_path / "out.csv"
    result = invoke("certificates", "export", "-o", str(path))
    assert result.exit_code == 1
    assert "incomplete" in result.output
    assert "interrupted" in result.output


def test_unwritable_file(invoke, named, tmp_path):
    result = invoke("certificates", "export", "-o", str(tmp_path))
    assert result.exit_code == 1
    assert "Cannot write" in result.output


def test_error(invoke, named):
    named.certificates.export.side_effect = AcmeehAdminError(400, "bad filter")
    result = invoke("certificates", "export")
    assert result.exit_code == 1
    assert "bad filter" in result.output

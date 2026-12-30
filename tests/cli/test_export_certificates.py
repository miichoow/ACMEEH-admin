"""CLI: certificates export."""

from __future__ import annotations

from unittest.mock import MagicMock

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
    def interrupted(file, **kwargs):
        file.write(b"first")
        raise AcmeehConnectionError("interrupted")

    named.certificates.export.side_effect = interrupted
    path = tmp_path / "out.csv"
    result = invoke("certificates", "export", "-o", str(path))
    assert result.exit_code == 1
    assert "incomplete" in result.output
    assert "interrupted" in result.output


@pytest.mark.parametrize(
    "error", [AcmeehAdminError(400, "bad filter"), AcmeehConnectionError("refused")]
)
def test_a_refused_export_leaves_an_existing_file_alone(invoke, named, tmp_path, error):
    named.certificates.export.side_effect = error
    path = tmp_path / "out.csv"
    path.write_bytes(b"previous export")
    result = invoke("certificates", "export", "-o", str(path))
    assert result.exit_code == 1
    assert path.read_bytes() == b"previous export"
    assert "incomplete" not in result.output


def test_an_empty_export_replaces_the_file(invoke, named, tmp_path):
    named.certificates.export.side_effect = None
    path = tmp_path / "out.csv"
    path.write_bytes(b"previous export")
    assert invoke("certificates", "export", "-o", str(path)).exit_code == 0
    assert path.read_bytes() == b""


def test_a_disk_that_fills_up_at_the_end(invoke, named, tmp_path, monkeypatch):
    """The last bytes are only written when the file is closed."""

    def full(path, mode):
        file = MagicMock()
        file.close.side_effect = [OSError("No space left on device"), None]
        return file

    monkeypatch.setattr("acmeeh_admin.cli.certificates.open", full, raising=False)
    result = invoke("certificates", "export", "-o", str(tmp_path / "out.csv"))
    assert result.exit_code == 1
    assert "No space left on device" in result.output
    assert "exported" not in result.output


def test_unwritable_file(invoke, named, tmp_path):
    result = invoke("certificates", "export", "-o", str(tmp_path))
    assert result.exit_code == 1
    assert "Cannot write" in result.output


def test_error(invoke, named):
    named.certificates.export.side_effect = AcmeehAdminError(400, "bad filter")
    result = invoke("certificates", "export")
    assert result.exit_code == 1
    assert "bad filter" in result.output

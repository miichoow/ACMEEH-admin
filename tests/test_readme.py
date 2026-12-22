"""The README documents the whole public API."""

from __future__ import annotations

import re
from pathlib import Path

import acmeeh_admin

README = Path(__file__).parent.parent / "README.md"


def test_public_api_section_lists_every_export():
    text = README.read_text(encoding="utf-8")
    section = text.split("### Public API", 1)[1].split("###", 1)[0]
    listed = re.findall(r"^    (\w+),", section, re.MULTILINE)
    assert sorted(listed) == sorted(acmeeh_admin.__all__)

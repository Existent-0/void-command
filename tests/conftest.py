from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from p4kbuilder import write_p4k  # noqa: E402

SAMPLES = Path(__file__).parent / "samples"


@pytest.fixture
def profile_xml() -> bytes:
    return (SAMPLES / "defaultProfile.xml").read_bytes()


@pytest.fixture
def actionmaps_xml() -> bytes:
    return (SAMPLES / "actionmaps.xml").read_bytes()


@pytest.fixture
def global_ini() -> bytes:
    return (SAMPLES / "global.ini").read_bytes()


@pytest.fixture
def make_channel(tmp_path, profile_xml, actionmaps_xml, global_ini):
    """Build a fake channel folder. Options: binary profile, with/without actionmaps."""

    def _make(*, binary=True, with_actionmaps=True, language=None, encrypt=None):
        from dudecmd.importer import cryxml

        ch = tmp_path / "LIVE"
        ch.mkdir(exist_ok=True)
        prof = profile_xml
        if binary:
            import xml.etree.ElementTree as ET

            prof = cryxml.build(ET.fromstring(profile_xml))
        write_p4k(
            ch / "Data.p4k",
            {
                "Data/Libs/Config/defaultProfile.xml": prof,
                "Data/Localization/english/global.ini": global_ini,
                "Data/Textures/unrelated.dds": b"\x00" * 300,
            },
            encrypt=encrypt,
        )
        if with_actionmaps:
            am = ch / "user/client/0/Profiles/default/actionmaps.xml"
            am.parent.mkdir(parents=True, exist_ok=True)
            am.write_bytes(actionmaps_xml)
        if language:
            (ch / "user.cfg").write_text(f"g_language = {language}\n")
        return ch

    return _make


@pytest.fixture(autouse=True)
def _own_data_folder(tmp_path_factory, monkeypatch):
    """Every test gets its own app data folder, so nothing reads or writes the player's
    (notes, contracts, settings). Tests that need a particular one set it themselves."""
    import os

    if "DUDECMD_HOME" not in os.environ:
        monkeypatch.setenv("DUDECMD_HOME", str(tmp_path_factory.mktemp("home")))

"""Suggest a Keybind on screen (Qt offscreen), on a fake channel in tmp_path."""

from __future__ import annotations

import os

import pytest

from dudecmd.binds.combo import Combo
from dudecmd.binds.session import DIRECT, LAYOUT, BindSession
from dudecmd.importer.model import STATUS_READY


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture
def session(make_channel, tmp_path, monkeypatch):
    monkeypatch.setenv("DUDECMD_HOME", str(tmp_path / "home"))
    config = {"push_to_talk": {"triggers": ["capslock"]}, "behavior": {"abort_hotkeys": []}}
    return BindSession.build(make_channel(), config, cache_root=tmp_path / "cache")


def _unbound(session):
    return next(
        a for a in session.actions
        if a.status != STATUS_READY and not any(Combo.from_bind(b) for b in a.binds)
    )  # fmt: skip


def test_the_dialog_offers_free_keys_and_picks_the_first(qapp, session):
    from dudecmd.ui.suggest_dialog import SuggestDialog

    action = _unbound(session)
    dlg = SuggestDialog(session, action)
    chips = dlg.chip_group.buttons()
    assert chips and chips[0].isChecked()
    assert dlg.picked is not None and dlg.ok.isEnabled()
    assert dlg.ok.objectName() == "primary"
    assert [
        b.objectName() for b in dlg.findChildren(type(dlg.ok)) if b.objectName() == "primary"
    ] == ["primary"]
    assert dlg.changes()[0].combo == dlg.picked


def test_purpose_changes_the_suggestions(qapp, session):
    from dudecmd.binds.suggest import VOICE
    from dudecmd.ui.suggest_dialog import SuggestDialog

    dlg = SuggestDialog(session, _unbound(session))
    hands = dlg.picked
    dlg.purpose_buttons[VOICE].setChecked(True)
    assert dlg.purpose == VOICE and dlg.picked is not None
    assert len(dlg.picked.modifiers) >= len(hands.modifiers)


def test_a_taken_key_of_your_own_is_explained(qapp, session):
    from dudecmd.ui.suggest_dialog import SuggestDialog

    action = _unbound(session)
    dlg = SuggestDialog(session, action)
    dlg.own = Combo.parse("escape")  # as if captured
    dlg._fill()
    assert dlg.picked == Combo.parse("escape")
    assert not dlg.ok.isEnabled() and dlg.warn.text().startswith("⚠")


def test_how_asks_every_time_with_nothing_picked(qapp):
    from dudecmd.ui.suggest_dialog import HowDialog

    how = HowDialog()
    assert how.how() is None and not how.ok.isEnabled()
    how.buttons[LAYOUT].setChecked(True)
    assert how.ok.isEnabled() and how.name.isEnabled()
    how.name.setText("  ")
    assert not how.ok.isEnabled()
    how.buttons[DIRECT].setChecked(True)
    assert how.ok.isEnabled() and not how.name.isEnabled()

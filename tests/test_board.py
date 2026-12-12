"""The Contract Board overlay and the contract strip (spec 7.5, 7.6)."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QCheckBox, QLabel
from test_contracts import game
from test_ui import qapp, service  # noqa: F401
from test_voice import index  # noqa: F401

from dudecmd.contracts.model import Contract, ContractStore


@pytest.fixture
def focus_calls(monkeypatch):
    from dudecmd import system

    calls = []
    monkeypatch.setattr(system, "active_window", lambda: 4242)
    monkeypatch.setattr(system, "focus_window", lambda h: calls.append(h) or True)
    return calls


def _store(tmp_path) -> ContractStore:
    store = ContractStore(tmp_path / "contracts.json")
    for cid, title, legs in (
        ("a", "Covalex A", [("Waste", 12, "Brookfield", "Waukesha")]),
        ("b", "Covalex B", [("Potassium", 8, "Milwaukee", "Waukesha")]),
    ):
        c = Contract(cid, title=title, accepted_at=cid)
        for cargo, scu, frm, to in legs:
            lg = c.add_leg()
            lg.put("cargo", cargo)
            lg.put("scu", scu)
            lg.put("pickup", frm)
            lg.put("dropoff", to)
        store.active[cid] = c
    return store


def _board(service, tmp_path, store=None):  # noqa: F811
    from dudecmd.ui.overlays.contracts import ContractBoard

    store = store or _store(tmp_path)
    return ContractBoard(service, store, game=game), store


def _texts(board) -> str:
    return " | ".join(w.text() for w in board.scroll.widget().findChildren(QLabel))


def test_opens_takes_input_and_closes_back_to_the_game(service, qapp, tmp_path, focus_calls):  # noqa: F811
    board, _ = _board(service, tmp_path)
    assert board.windowFlags() & Qt.WindowType.WindowTransparentForInput and not board.isVisible()
    board.start_editing()
    assert board.isVisible() and not board.windowFlags() & Qt.WindowType.WindowTransparentForInput
    QTest.keyClick(board, Qt.Key.Key_Escape)
    assert not board.editing and not board.isVisible() and focus_calls == [4242]


def test_by_stop_lists_what_to_do_where(service, qapp, tmp_path, focus_calls):  # noqa: F811
    board, store = _board(service, tmp_path)
    board.start_editing()
    text = _texts(board)
    assert "Brookfield" in text and "Pick up 12 SCU Waste" in text
    assert text.index("Brookfield") < text.index("Milwaukee") < text.index("Waukesha")
    board.set_view("contract")
    assert "Covalex A" in _texts(board) and service.config["contracts"]["board"]["view"] == (
        "contract"
    )
    board.set_view("cargo")
    assert "Potassium" in _texts(board) and "Milwaukee → Waukesha" in _texts(board)
    board.stop_editing()


def test_crossing_off_saves_and_finished_stops_go_last(service, qapp, tmp_path, focus_calls):  # noqa: F811
    board, store = _board(service, tmp_path)
    board.start_editing()
    first = board.scroll.widget().findChildren(QCheckBox)[0]
    first.setChecked(True)  # Brookfield's pickup
    assert store.active["a"].legs[0].done
    assert ContractStore(tmp_path / "contracts.json").active["a"].legs[0].done
    assert [p for p, _r in board._stop_rows][-1] in ("Brookfield", "Waukesha")
    assert "<s>" in _texts(board)  # crossed off by shape, not only color
    board.stop_editing()


def test_stops_move_and_keep_their_order(service, qapp, tmp_path, focus_calls):  # noqa: F811
    board, store = _board(service, tmp_path)
    board.start_editing()
    board.move_to("Waukesha", 0)
    assert [p for p, _r in board._stop_rows] == ["Waukesha", "Brookfield", "Milwaukee"]
    board.move_to("Waukesha", 3)  # to the end (a drop position below the last)
    assert [p for p, _r in board._stop_rows] == ["Brookfield", "Milwaukee", "Waukesha"]
    assert ContractStore(tmp_path / "contracts.json").stop_order == store.stop_order
    board.stop_editing()


def test_unsure_fields_show_and_can_be_filled_in(service, qapp, tmp_path, focus_calls, monkeypatch):  # noqa: F811
    from PySide6.QtWidgets import QInputDialog

    store = ContractStore(tmp_path / "contracts.json")
    c = Contract("x", title="Red Wind")
    lg = c.add_leg()
    lg.put("cargo", "Agricum", "guess")
    lg.put("dropoff", "Port Tressler")
    store.active["x"] = c
    board, _ = _board(service, tmp_path, store)
    board.start_editing()
    text = _texts(board)
    assert "~Agricum" in text and ">?</a>" in text  # a guess, and an unknown SCU
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a, **k: ("Agricium", True))
    monkeypatch.setattr(QInputDialog, "getInt", lambda *a, **k: (24, True))
    board._fill(f"cargo:{lg.id}")
    board._fill(f"scu:{lg.id}")
    assert (lg.cargo, lg.scu, lg.source["cargo"], lg.sureness("cargo")) == (
        "Agricium",
        24,
        "hand",
        "sure",
    )
    assert "~" not in _texts(board)
    board.stop_editing()


def test_hide_show_and_remove_contracts(service, qapp, tmp_path, focus_calls):  # noqa: F811
    board, store = _board(service, tmp_path)
    board.start_editing()
    board.hide_contract("a")
    assert [c.id for c in store.board()] == ["b"] and "1 hidden" in board.footer.text()
    board._footer_link("unhide")
    assert len(store.board()) == 2
    assert board.remove_contract("b", ask=False)
    assert list(store.active) == ["a"]
    board.stop_editing()


def test_the_empty_board_says_why(service, qapp, tmp_path):  # noqa: F811
    service.config["active_channel"] = ""
    board, _ = _board(service, tmp_path, ContractStore(tmp_path / "none.json"))
    assert "game folder" in _texts(board)
    service.config["active_channel"] = str(tmp_path)
    board.refresh()
    assert "No contracts yet" in _texts(board)


def test_amounts_are_the_total_only(service, qapp, tmp_path):  # noqa: F811
    """The log says how much, not which boxes, so no box breakdown is guessed."""
    service.config.setdefault("contracts", {})["show_boxes"] = True  # an old setting
    board, _ = _board(service, tmp_path)
    assert "× 8" not in _texts(board) and "12 SCU" in _texts(board)


def test_the_strip_shows_the_next_stop_only_when_on(service, qapp, tmp_path):  # noqa: F811
    from dudecmd.ui.overlays.contracts import ContractStrip

    store = _store(tmp_path)
    service.config.setdefault("contracts", {})["strip_on"] = False
    strip = ContractStrip(service, store)
    assert strip.text.text() == "Next: Brookfield: pick up 12 SCU Waste"
    assert not strip.isVisible()  # switched off
    service.config.setdefault("contracts", {})["strip_on"] = True
    strip.refresh()
    assert strip.isVisible()
    assert strip.windowFlags() & Qt.WindowType.WindowTransparentForInput
    strip.start_editing()
    assert not strip.editing  # never clickable
    store.active.clear()
    strip.refresh()
    assert not strip.isVisible()


def test_board_and_strip_join_the_overlay_system(service, qapp, tmp_path, focus_calls):  # noqa: F811
    from dudecmd.ui.overlays.contracts import ContractStrip
    from dudecmd.ui.overlays.manager import OverlayManager

    m = OverlayManager(service)
    board, store = _board(service, tmp_path)
    strip = ContractStrip(service, store, board=board)
    m.register(board, "Contract Board", interactive=True)
    m.register(strip, "Contract Board", arranged=False)
    board.editing_changed.connect(lambda _on: strip.show_when_closed())
    service.config.setdefault("contracts", {})["strip_on"] = True
    strip.refresh()
    assert strip.isVisible()  # closed: the small size, in the board's spot and width
    full = board.saved_geometry()
    assert strip.geometry().topLeft() == full.topLeft() and strip.width() == full.width()
    assert m.arrangeable() == [board]  # one box in Arrange All
    board.start_editing()
    assert not strip.isVisible()  # one box: the full size is showing
    board.stop_editing()
    assert strip.isVisible()
    assert m.toggle_focus() is True and board.editing  # Overlay Focus opens it too
    m.toggle_focus()
    assert not board.editing
    assert int(board.winId()) in service.overlay_windows  # masked from OCR


def test_contract_phrases_are_app_commands():
    from dudecmd.pipeline import APP_PHRASES

    assert APP_PHRASES["app:show_contracts"] == ["show contracts"]
    assert APP_PHRASES["app:hide_contracts"] == ["hide contracts"]
    assert APP_PHRASES["app:next_stop"] == ["next stop"]


def test_edit_notes_opens_only_the_notes(service, qapp, tmp_path, focus_calls):  # noqa: F811
    from dudecmd.ui.overlays.manager import OverlayManager
    from dudecmd.ui.overlays.notes import Notes

    m = OverlayManager(service)
    board, _ = _board(service, tmp_path)
    m.register(board, "Contract Board", interactive=True)
    (tmp_path / "notes").mkdir()
    notes = Notes(service, m, tmp_path / "notes")
    box = notes.new_note("Run", editing=False)
    assert notes.edit_all() is True and box.editing and not board.editing
    notes.edit_all()
    assert not box.editing

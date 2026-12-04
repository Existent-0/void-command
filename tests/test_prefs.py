"""Preferences timings, sequence sharing choices, the sequence list menu, resizable boxes."""

from __future__ import annotations

from test_input import kb, modes  # noqa: F401
from test_ui import qapp, service  # noqa: F401
from test_voice import index  # noqa: F401

from dudecmd.input.activation import HOLD, TimingSettings, build_plan
from dudecmd.store.commands import ACTION_STEP, WAIT_STEP, CommandSet, SequenceStep
from dudecmd.store.share import export_sequences, import_sequences, sequence_names

GEAR = "ship_general/v_toggle_gear"
SELF_DESTRUCT = "ship_general/v_self_destruct"


def test_default_hold_lengthens_holds_but_never_shortens_them(modes):  # noqa: F811
    long_hold = kb("backspace", "delayed_press_long")  # the game needs 1.5 s
    assert build_plan(long_hold, modes, TimingSettings(default_hold_ms=600)).press_ms == 1600
    plan = build_plan(long_hold, modes, TimingSettings(default_hold_ms=2500))
    assert plan.family == HOLD and plan.press_ms == 2500
    # A time set by hand wins over the preference.
    by_hand = build_plan(long_hold, modes, TimingSettings(default_hold_ms=600), hold_ms=1800)
    assert by_hand.press_ms == 1800
    config = {"behavior": {"tap_ms": 40}, "preferences": {"hold_ms": 700}}
    t = TimingSettings.from_config(config)
    assert t.default_hold_ms == 700 and t.continuous_hold_ms == 700
    assert TimingSettings().continuous_hold_ms == 1000


def test_import_just_the_sequences_you_pick():
    src = CommandSet()
    for name in ("Alpha", "Bravo", "Charlie"):
        s = src.add_sequence(name)
        s.steps = [SequenceStep(ACTION_STEP, GEAR)]
    data = export_sequences(src.sequences)
    assert sequence_names(data) == ["Alpha", "Bravo", "Charlie"]
    dst = CommandSet()
    result = import_sequences(data, dst, only={0, 2})
    assert [s.name for s in result.added] == ["Alpha", "Charlie"]
    assert [s.name for s in dst.sequences] == ["Alpha", "Charlie"]


def test_sequence_list_menu_actions_and_editor_defaults(service, qapp):  # noqa: F811
    from dudecmd.ui.bridge import Bridge
    from dudecmd.ui.sequences_tab import SequencesTab

    service.config["preferences"] = {
        "hold_ms": 0,
        "wait_ms": 1250,
        "after_press_ms": 220,
        "after_hold_ms": 480,
    }
    tab = SequencesTab(service, Bridge(service))
    assert tab.import_btn.text() == "Import" and tab.export_btn.text() == "Export"
    assert not hasattr(tab.editor, "test_btn")
    a = service.commands.add_sequence("Alpha")
    b = service.commands.add_sequence("Bravo")
    tab.refresh()
    tab._select(a.id)
    ed = tab.editor
    ed._add_wait()
    assert a.steps[-1].type == WAIT_STEP and a.steps[-1].wait_ms == 1250
    ed._insert([SequenceStep(ACTION_STEP, GEAR), SequenceStep(ACTION_STEP, SELF_DESTRUCT)])
    delays = {st.action_id: st.delay_after_ms for st in a.steps if st.type == ACTION_STEP}
    if service.action(GEAR) and service.action(SELF_DESTRUCT):
        assert delays == {GEAR: 220, SELF_DESTRUCT: 480}  # a tap, then a hold
    copied = a.steps[-1]
    copied.delay_after_ms = 999
    ed.steps.setCurrentRow(len(a.steps) - 1)
    ed._duplicate()
    assert a.steps[-1].delay_after_ms == 999  # a copy keeps its own timing

    tab.set_enabled([a, b], False)
    assert not a.enabled and not b.enabled
    tab.duplicate(a)
    assert any(s.name == "Alpha (Copy)" for s in service.commands.sequences)
    tab.delete([a, b], ask=False)
    names = [s.name for s in service.commands.sequences]
    assert "Alpha" not in names and "Bravo" not in names and "Alpha (Copy)" in names


def test_reply_shows_the_main_voice_and_boxes_resize(service, qapp):  # noqa: F811
    from PySide6.QtWidgets import QListWidget

    from dudecmd.ui.widgets.reply import ReplyPicker
    from dudecmd.ui.widgets.resize import BoxGrip

    picker = ReplyPicker(voices=lambda: [], main_voice=lambda: "Burnout")
    assert picker.combo.itemText(0) == "Current Main Voice (Burnout)"

    box = QListWidget()
    cfg: dict = {}
    grip = BoxGrip(box, "test_box", cfg, 140)
    assert box.maximumHeight() == 140
    grip.set_height(320)
    assert box.maximumHeight() == 320 and cfg["ui"]["box_heights"]["test_box"] == 320
    grip.set_height(5)  # never smaller than two rows
    assert box.maximumHeight() >= grip.min_height() > 5
    saved = cfg["ui"]["box_heights"]["test_box"]
    again = BoxGrip(QListWidget(), "test_box", cfg, 140)  # remembered next time
    assert again.target.maximumHeight() == saved


def test_double_bound_actions_use_the_preferred_device():
    from dudecmd.importer.model import Action, Bind
    from dudecmd.pipeline import choose_bind, voice_binds

    a = Action("x/fire", "x", "fire", "Weapons", "Ship", "Fire", "fire", "", None)
    a.binds = [
        Bind("keyboard", 1, "f"),
        Bind("mouse", 1, "mouse4"),
        Bind("joystick", 1, "button1"),
    ]
    assert [b.device for b in voice_binds(a)] == ["keyboard", "mouse"]
    assert choose_bind(a, None).device == "keyboard"
    assert choose_bind(a, None, "mouse").device == "mouse"
    assert choose_bind(a, "keyboard:f", "mouse").device == "keyboard"  # picked by hand wins


def test_coach_tips_close_from_a_corner_menu(service, qapp):  # noqa: F811
    from test_extras import _entry

    from dudecmd.ui.bridge import Bridge
    from dudecmd.ui.test_tab import TestTab

    tab = TestTab(service, Bridge(service))
    tab.entries = [_entry("", None, 0.0), _entry("", None, 0.0)]
    tab._coach()
    from PySide6.QtWidgets import QPushButton

    closes = [b for b in tab.findChildren(QPushButton) if b.objectName() == "tipClose"]
    assert closes
    texts = [a.text() for a in closes[0].menu_.actions()]
    assert texts == ["Dismiss", "Don't Show Again"]
    closes[0].menu_.actions()[1].trigger()
    assert service.config["ui"]["coach_dismissed"]


def test_preferences_and_keybinds_layout(service, qapp):  # noqa: F811
    from PySide6.QtWidgets import QLabel

    from dudecmd.ui.settings import SettingsDialog

    d = SettingsDialog(service, None, "Preferences")
    assert not hasattr(d, "pref_device")  # keyboard is always preferred; no setting
    assert d.pref_hold.specialValueText().startswith("Default game time (")
    assert d.pref_hold.specialValueText().endswith(" ms)")
    texts = [w.text() for w in d.findChildren(QLabel)]
    assert any("sub-optimal performance" in t for t in texts)
    cards = [w.text() for w in d.findChildren(QLabel) if w.objectName() == "cardTitle"]
    assert "User Settings" not in cards  # no card by that name

    # Push-to-Talk and Open Mic share the Dictation page; hotkeys stay on Keybinds; how
    # keys are pressed and Risky Commands are Preferences.
    def cards(page):
        return [w.text() for w in d.stack.widget(d.pages[page]).findChildren(QLabel)]

    assert {"Push-to-Talk", "Open Mic", "Speech Recognition"} <= set(cards("Dictation"))
    assert {"Microphone", "Play through"} <= set(cards("Audio"))
    assert "Microphone" not in cards("Dictation") and "Play through" not in cards("Vocal Feedback")
    # Push-to-talk is on Keybinds too, always the same keys (and no Discord tip there).
    assert {"Abort Sequence", "Push-to-Talk"} <= set(cards("Keybinds"))
    assert "Using Discord with Friends?" not in cards("Keybinds")
    d.kb_triggers.add_text("f9")
    assert d.triggers.texts() == d.kb_triggers.texts() and "f9" in d.triggers.texts()
    d.triggers.set_texts(["f10"])
    assert d.kb_triggers.texts() == ["f10"] == d.result_config()["push_to_talk"]["triggers"]
    assert {"Key Presses", "Risky Commands"} <= set(cards("Preferences"))
    assert "Risky Commands" not in cards("Accessibility")
    # Each "When to Speak" reply has its own switch.
    d.aborted_on.setChecked(False)
    d.unavailable_on.setChecked(False)
    fb = d.result_config()["feedback"]
    assert fb["confirmed_on"] and fb["repeat_on"]
    assert not fb["aborted_on"] and not fb["unavailable_on"]
    # The Listen buttons live in the Voice card; there's no separate samples card.
    assert "Hear Samples" not in texts
    assert d.result_config()["preferences"]["prefer_device"] == "keyboard"
    # Reset to Defaults puts the times back (applied with OK, like everything else).
    from dudecmd.store.config import DEFAULTS

    d.pref_wait.setValue(4000)
    d.tap.setValue(120)
    d.reset_preferences()
    c = d.result_config()
    assert c["preferences"]["wait_ms"] == DEFAULTS["preferences"]["wait_ms"]
    assert c["behavior"]["tap_ms"] == DEFAULTS["behavior"]["tap_ms"]


def test_export_button_writes_a_file_that_imports(service, qapp, tmp_path, monkeypatch):  # noqa: F811
    import json

    from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox

    from dudecmd.ui import sequence_chooser
    from dudecmd.ui.bridge import Bridge
    from dudecmd.ui.sequences_tab import SequencesTab

    tab = SequencesTab(service, Bridge(service))
    for name, phrase in (("Alpha", "alpha mode"), ("Bravo", "bravo mode"), ("Charlie", "go c")):
        s = service.commands.add_sequence(name)
        s.phrases = [phrase]
        s.steps = [SequenceStep(ACTION_STEP, GEAR)]
    tab.refresh()

    seen = {}

    def fake_exec(dlg):
        seen["rows"] = dlg.list.count()
        dlg.search.setText("bravo")  # search narrows the list...
        assert sum(not dlg.list.item(i).isHidden() for i in range(dlg.list.count())) == 1
        dlg._set_all_off = [dlg.list.item(i) for i in range(dlg.list.count())]
        for it in dlg._set_all_off:
            it.setCheckState(sequence_chooser.Qt.CheckState.Unchecked)
        dlg._set_shown(True)  # ...and Select All only ticks what's showing
        return QDialog.DialogCode.Accepted

    out = tmp_path / "shared.sequences.json"
    monkeypatch.setattr(sequence_chooser.SequenceChooser, "exec", fake_exec)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    tab.export_btn.click()  # the real button, as a player would press it
    assert seen["rows"] == 3
    data = json.loads(out.read_text(encoding="utf-8"))
    assert [s["name"] for s in data["sequences"]] == ["Bravo"]
    assert "bind_choice" not in json.dumps(data)

    # Someone else imports it.
    for s in list(service.commands.sequences):
        service.commands.remove_sequence(s.id)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(out), ""))
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    tab.import_btn.click()
    assert [s.name for s in service.commands.sequences] == ["Bravo"]
    assert service.commands.sequences[0].phrases == ["bravo mode"]

"""Accessibility: talking, voice control, confirm, sticky holds, captions, look, keyboard."""

from __future__ import annotations

import numpy as np
from test_ui import qapp, service  # noqa: F401
from test_voice import index, make_pipeline  # noqa: F401

from dudecmd.matching.matcher import Matcher
from dudecmd.matching.normalize import normalize
from dudecmd.pipeline import EXECUTE, Job
from dudecmd.store.commands import Command, CommandSet, SequenceStep

GEAR = "ship_general/v_toggle_gear"
DESTRUCT = "ship_general/v_self_destruct"


def say(p, text):
    p.engine.text = text
    return p.process(np.zeros(16000, np.float32), 0.0)


def run_queued(p):
    while not p._exec_q.empty():
        job = p._exec_q.get_nowait()
        p.run_job(Job(job.decision, job.t_release))


# -- matching -----------------------------------------------------------------------------------


def test_stutter_and_hesitations_are_smoothed():
    assert normalize("la- landing gear", stutter=True) == "landing gear"
    assert normalize("gear gear down", stutter=True) == "gear down"
    assert normalize("umm er landing gear", stutter=True) == "landing gear"
    assert normalize("gear gear down") == "gear gear down"  # off: left alone


def test_strict_and_relaxed_phrases():
    m = Matcher(threshold=85)
    m.set_phrases({"a": ["landing gear"], "b": ["quantum drive"]})
    near = "landin gear"
    base = m.match(near).score
    m.set_phrases(
        {"a": ["landing gear"], "b": ["quantum drive"]}, {"a": {"landing gear": "strict"}}
    )
    assert m.needs("strict") >= 92 and m.needs("relaxed") < m.threshold
    if base < 92:
        assert not m.match(near).accepted
    assert m.match("landing gear").accepted
    cs = CommandSet([Command("c1", GEAR, ["gear"], phrase_modes={"gear": "relaxed"})])
    again = CommandSet.from_json(cs.to_json())
    assert again.phrase_modes() == {"c1": {"gear": "relaxed"}}


# -- pipeline -----------------------------------------------------------------------------------


def test_sticky_hold_keeps_the_key_down_until_release(index, tmp_path):  # noqa: F811
    cs = CommandSet([Command("c1", DESTRUCT, ["self destruct"], sticky=True)])
    p, sender, _fb = make_pipeline(index, "", cs, tmp_path)
    p.reload_phrases()
    assert say(p, "self destruct").kind == EXECUTE
    run_queued(p)
    downs = [e for e in sender.sequence() if e.startswith("down")]
    ups = [e for e in sender.sequence() if e.startswith("up")]
    assert downs and not ups and p.held
    say(p, "let go")  # built-in, because a command is sticky
    assert not p.held
    assert sorted(e[3:] for e in sender.sequence() if e.startswith("up")) == sorted(
        e[5:] for e in downs
    )


def test_abort_lets_go_of_sticky_keys(index, tmp_path):  # noqa: F811
    cs = CommandSet([Command("c1", DESTRUCT, ["self destruct"], sticky=True)])
    p, sender, _fb = make_pipeline(index, "", cs, tmp_path)
    p.reload_phrases()
    say(p, "self destruct")
    run_queued(p)
    assert p.held
    assert p.abort()
    assert not p.held and any(e.startswith("up") for e in sender.sequence())


def test_risky_commands_wait_for_confirm(index, tmp_path):  # noqa: F811
    cs = CommandSet(
        [Command("c1", DESTRUCT, ["self destruct"]), Command("c2", GEAR, ["landing gear"])]
    )
    p, sender, fb = make_pipeline(index, "", cs, tmp_path)
    fb.prompt = lambda: fb.played.append("prompt")
    prompts = []
    p.on_prompt = prompts.append
    p.confirm_ids = {DESTRUCT}
    p.reload_phrases()
    say(p, "self destruct")
    assert p.pending is not None and p._exec_q.empty()
    assert prompts and "confirm" in prompts[0] and "prompt" in fb.played
    say(p, "confirm")
    assert p.pending is None and not p._exec_q.empty()
    run_queued(p)
    assert sender.sequence()
    # Anything else cancels it, and is handled as usual.
    sender.events.clear()
    say(p, "self destruct")
    say(p, "landing gear")
    assert p.pending is None
    run_queued(p)
    assert sender.sequence() == ["down lalt", "down g", "up g", "up lalt"]  # only the gear


def test_risky_commands_wait_for_your_own_phrase(index, tmp_path):  # noqa: F811
    cs = CommandSet([Command("c1", DESTRUCT, ["self destruct"])])
    p, sender, fb = make_pipeline(index, "", cs, tmp_path)
    fb.prompt = lambda: None
    prompts = []
    p.on_prompt = prompts.append
    p.confirm_ids = {DESTRUCT}
    p.confirm_phrase = "make it so"
    p.reload_phrases()
    say(p, "self destruct")
    assert p.pending is not None and "“make it so”" in prompts[0]
    say(p, "confirm")  # not the phrase any more: cancels
    assert p.pending is None and p._exec_q.empty()
    say(p, "self destruct")
    say(p, "make it so")
    assert p.pending is None and not p._exec_q.empty()


def test_repeat_and_open_mic_never_skip_confirm(index, tmp_path):  # noqa: F811
    cs = CommandSet([Command("c1", DESTRUCT, ["self destruct"])])
    p, sender, fb = make_pipeline(index, "", cs, tmp_path)
    fb.prompt = lambda: fb.played.append("prompt")
    p.on_prompt = lambda _text: None
    p.voice_control = True
    p.confirm_ids = {DESTRUCT}
    p.reload_phrases()
    say(p, "self destruct")
    say(p, "confirm")
    run_queued(p)
    sender.events.clear()
    say(p, "repeat that")  # asks again instead of running it straight away
    assert p.pending is not None and p._exec_q.empty()
    p.pending = None

    p.engine.text = "self destruct"
    p.process(np.zeros(16000, np.float32), 0.0, open_mic=True)
    assert p.pending is not None and p._exec_q.empty()
    assert not sender.sequence()


def test_voice_control_phrases(index, tmp_path):  # noqa: F811
    cs = CommandSet([Command("c1", GEAR, ["landing gear"])])
    p, sender, _fb = make_pipeline(index, "", cs, tmp_path)
    seen = []
    p.on_app = seen.append
    p.reload_phrases()
    say(p, "open settings")
    assert seen == []  # off by default
    p.voice_control = True
    p.reload_phrases()
    say(p, "open settings")
    say(p, "show void command")
    assert seen == ["settings", "show"]
    say(p, "landing gear")
    run_queued(p)
    sender.events.clear()
    say(p, "repeat that")
    run_queued(p)
    assert sender.sequence() == ["down lalt", "down g", "up g", "up lalt"]


# -- talking ------------------------------------------------------------------------------------


class FakeBuffer:
    rate = 16000

    def __init__(self):
        self.recording = False
        self.listener = None

    def start(self):
        self.recording = True

    def stop(self):
        self.recording = False
        return np.zeros(16000, np.float32)


class FakeMic:
    def __init__(self):
        self.buffer = FakeBuffer()


def test_toggle_to_talk_and_stop_after_silence(service):  # noqa: F811
    from dudecmd.service import SilenceWatch

    finished = []
    service.pipeline.recording_started = lambda: None
    service.pipeline.recording_finished = lambda audio, t: finished.append(t)
    service.mic = FakeMic()
    service.config["access"]["talk_mode"] = "toggle"
    service._ptt_down()
    service._ptt_up()  # ignored: still listening
    assert service.mic.buffer.recording and not finished
    service._ptt_down()  # second press ends it
    assert not service.mic.buffer.recording and len(finished) == 1

    w = SilenceWatch()
    w.after_s = 1.0
    loud = np.full(1600, 0.1, np.float32)
    quiet = np.zeros(1600, np.float32)
    assert not w.feed(quiet, 16000)  # silence before you speak doesn't count
    assert not w.feed(loud, 16000)
    stops = [w.feed(quiet, 16000) for _ in range(12)]
    assert stops[-1] and not stops[0]


def test_patient_and_stutter_reach_the_matcher(service):  # noqa: F811
    from dudecmd.matching.matcher import PATIENT, PATIENT_MARGIN

    service.config["access"].update(patient=True, stutter=True)
    service._apply_access()
    assert service.matcher.threshold <= PATIENT and service.matcher.margin == PATIENT_MARGIN
    assert service.matcher.stutter
    service.config["access"].update(patient=False, stutter=False)
    service._apply_access()
    assert service.matcher.threshold > PATIENT and not service.matcher.stutter


# -- hearing ------------------------------------------------------------------------------------


def test_captions_silent_mode_and_say_again_volume(tmp_path, monkeypatch):
    import json
    import wave

    from dudecmd.feedback.packs import VoicePack
    from dudecmd.feedback.player import FeedbackPlayer, FeedbackSettings

    folder = tmp_path / "Pilot"
    folder.mkdir()
    for name in ("confirmed.wav", "repeat.wav"):
        with wave.open(str(folder / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(48000)
            w.writeframes(b"\0\0" * 480)
    (folder / "pack.json").write_text(
        json.dumps({"name": "Pilot", "captions": {"confirmed.wav": "Copy that."}})
    )
    pack = VoicePack.load(folder)
    player = FeedbackPlayer(FeedbackSettings(pack, volume=0.8, repeat_volume=0.3))
    played, said = [], []
    monkeypatch.setattr(player, "_play_clip", lambda clip, name, volume=None: played.append(volume))
    player.on_played = said.append
    player.acknowledge()
    player.play("repeat")
    assert said == ["Copy that.", "Didn't catch that."]
    assert played == [None, 0.3]

    player = FeedbackPlayer(FeedbackSettings(pack, silent=True))
    import sys
    import types

    def no_sound(*_a, **_k):
        raise AssertionError("Visual Only played a sound")

    # A stand-in module, so this also runs where there's no audio system (CI on Linux).
    monkeypatch.setitem(sys.modules, "sounddevice", types.SimpleNamespace(play=no_sound))
    said.clear()
    player.on_played = said.append
    player.acknowledge()  # Visual Only: a caption, no sound
    assert said == ["Copy that."]


def test_bundled_voices_have_captions():
    from dudecmd.feedback.packs import bundled_voices_dir, discover_packs

    packs = {p.name: p for p in discover_packs(bundled_voices_dir())}
    voiced = [p for p in packs.values() if p.captions]
    assert voiced, "the voiced packs should carry captions"
    for p in voiced:
        for files in p.clips.values():
            for f in files:
                assert p.caption(f, "confirmed")


# -- look and keyboard --------------------------------------------------------------------------


def test_stylesheet_text_size_contrast_and_targets():
    from dudecmd.ui import access
    from dudecmd.ui.theme import load_theme

    theme = load_theme()
    base = {"access": {"high_contrast": "off"}}
    plain = access.stylesheet(theme, base)
    big = access.stylesheet(theme, {"access": {"text_size": "larger", "high_contrast": "off"}})
    assert "font-size: 15pt" in plain and "font-size: 19.5pt" in big
    hc = access.stylesheet(theme, {"access": {"high_contrast": "on"}})
    assert "#000000" in hc and "border-width: 2px" in hc
    targets = access.stylesheet(theme, {"access": {"big_targets": True, "high_contrast": "off"}})
    assert "min-height: 34px" in targets
    assert access.with_symbol("ok", "Ran", {"access": {"status_symbols": True}}) == "✓ Ran"
    assert access.with_symbol("ok", "Ran", {"access": {}}) == "Ran"


def test_accessibility_page_round_trip(service, qapp):  # noqa: F811
    from dudecmd.ui.settings import SettingsDialog

    d = SettingsDialog(service, None, "Accessibility")
    d.ensure_all()
    ap = d.access_page
    ap.talk_mode.setCurrentIndex(ap.talk_mode.findData("toggle"))
    ap.auto_stop.setCurrentIndex(ap.auto_stop.findData(1.5))
    ap.voice_control.setChecked(True)
    ap.simple.setChecked(True)
    ap.scale.setCurrentIndex(ap.scale.findData(150))
    assert ap.restart_btn.isVisibleTo(d) or not d.isVisible()
    d.volume.setValue(70)
    d.repeat_volume.setValue(40)
    c = d.result_config()
    a = c["access"]
    assert a["talk_mode"] == "toggle" and a["auto_stop_s"] == 1.5
    assert a["voice_control"] and a["simple_mode"] and a["scale"] == 150
    assert "spaceship_general/v_self_destruct" in a["confirm_actions"]
    assert c["feedback"]["repeat_volume"] == 0.4
    d.repeat_volume.setValue(70)  # the same as Volume: it follows Volume again
    assert d.result_config()["feedback"]["repeat_volume"] is None
    # Risky commands wait for a phrase you can change.
    assert a["confirm_phrase"] == "confirm"
    ap.confirm.setChecked(True)
    ap.confirm_phrase.setText("  Do It  Now ")
    assert "“do it now”" in ap.risky_row.hint()
    assert d.result_config()["access"]["confirm_phrase"] == "do it now"
    ap.confirm_phrase.setText("")
    assert d.result_config()["access"]["confirm_phrase"] == "confirm"


def test_sequence_steps_move_by_keyboard_and_chips_shift(service, qapp):  # noqa: F811
    from dudecmd.ui.bridge import Bridge
    from dudecmd.ui.sequences_tab import SequencesTab
    from dudecmd.ui.widgets.chips import ChipBar

    tab = SequencesTab(service, Bridge(service))
    s = service.commands.add_sequence("Alpha")
    s.steps = [SequenceStep("action", GEAR), SequenceStep("wait", wait_ms=500)]
    tab.refresh()
    tab._select(s.id)
    tab.editor.steps.setCurrentRow(0)
    tab.editor.move_step(1)
    assert [st.type for st in s.steps] == ["wait", "action"]
    assert tab.editor.steps.currentRow() == 1

    bar = ChipBar([("a", "A"), ("b", "B"), ("c", "C")])
    bar.shift_chip("a", 1)
    assert bar.order() == ["b", "a", "c"]
    bar.shift_chip("c", -5)
    assert bar.order()[0] == "c"


def test_simple_mode_hides_timing(service, qapp):  # noqa: F811
    from dudecmd.ui.bridge import Bridge
    from dudecmd.ui.commands_tab import CommandsTab

    service.config["access"]["simple_mode"] = True
    tab = CommandsTab(service, Bridge(service))
    assert tab.mode_pick.isHidden()
    tab.editor.show_action(DESTRUCT)
    assert tab.editor.hold_row.isHidden() and not tab.editor.sticky.isHidden()


def test_overlay_captions_prompt_and_symbols(service, qapp):  # noqa: F811
    from test_extras import _entry

    from dudecmd.ui.overlay import Overlay

    service.config["overlay"]["enabled"] = False
    service.config["access"].update(visual_only=True, status_symbols=True)
    ov = Overlay(service)
    assert ov.enabled  # Visual Only forces it on
    e = _entry("landing gear", "Landing gear", 95.0)
    e.ok = True
    ov.show_caption("Copy that.")
    ov.show_entry(e)
    assert ov.caption.startswith("✓") and ov.reply == "Copy that."
    ov.show_prompt("Say “confirm” to run Self Destruct")
    assert ov.status == "prompt" and "Self Destruct" in ov.command
    ov._hide_now()


def test_when_to_speak_switches_are_separate_and_old_settings_carry_over(tmp_path):
    import json

    from dudecmd.feedback.packs import ABORTED, CONFIRMED, REPEAT, UNAVAILABLE
    from dudecmd.feedback.player import FeedbackPlayer, FeedbackSettings
    from dudecmd.store.config import load_config

    path = tmp_path / "config.json"
    path.write_text(json.dumps({"feedback": {"confirmed_on": False, "repeat_on": True}}))
    fb = load_config(path)["feedback"]
    assert (fb["confirmed_on"], fb["aborted_on"]) == (False, False)
    assert (fb["repeat_on"], fb["unavailable_on"]) == (True, True)

    class Pack:
        def pick(self, name):
            return tmp_path / f"{name}.wav"

    s = FeedbackSettings(Pack(), confirmed_on=True, repeat_on=True, aborted_on=False,
                         unavailable_on=False)  # fmt: skip
    player = FeedbackPlayer(s)
    assert player._path_for(CONFIRMED) and player._path_for(REPEAT)
    assert player._path_for(ABORTED) is None and player._path_for(UNAVAILABLE) is None

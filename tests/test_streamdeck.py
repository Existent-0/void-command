"""Stream Deck: the plug-in file, the local link it talks to, and Settings › Stream Deck."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
import zipfile

import pytest
from test_voice import FakeFeedback, index  # noqa: F401

from dudecmd.input.base import RecordingSender
from dudecmd.pipeline import ActivityLog, VoicePipeline
from dudecmd.store.commands import Sequence, SequenceStep
from dudecmd.streamdeck import KEYBIND_ACTION, PLUGIN_UUID, SEQUENCE_ACTION, link, plugin

GEAR = "ship_general/v_toggle_gear"


@pytest.fixture
def service(index, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setenv("DUDECMD_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(link, "link_path", lambda: tmp_path / "link" / "streamdeck.json")
    from dudecmd.matching.matcher import Matcher
    from dudecmd.service import VoiceService
    from dudecmd.store.config import load_config

    s = VoiceService(load_config())
    s.set_index(index)
    s.matcher = Matcher()
    s.feedback = FakeFeedback()
    s.feedback._cache = {}  # Settings › Save reapplies the voice
    s.pipeline = VoicePipeline(
        engine=None,
        matcher=s.matcher,
        commands=s.commands,
        index=index,
        sender=RecordingSender(),
        guard=None,
        feedback=s.feedback,
        activity=ActivityLog(None),
    )
    yield s
    if s.streamdeck is not None:
        s.streamdeck.stop()


def add_sequence(service, name: str, group: str = "", enabled: bool = True) -> Sequence:
    seq = service.commands.add_sequence(name)
    seq.steps = [SequenceStep(action_id=GEAR)]
    seq.group = service.commands.ensure_group(group)
    seq.enabled = enabled
    return seq


# -- the plug-in file -------------------------------------------------------------------------


def test_plugin_version_has_four_numbers():
    assert plugin.plugin_version("0.13.0") == "0.13.0.0"
    assert plugin.plugin_version("1.2") == "1.2.0.0"
    assert plugin.plugin_version("0.14.0-beta.2") == "0.14.0.0"


def test_packed_plugin_has_everything_its_manifest_names(tmp_path):
    path = plugin.build(tmp_path / plugin.FILE_NAME, app_version="0.13.0")
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        root = f"{PLUGIN_UUID}.sdPlugin/"
        assert all(n.startswith(root) for n in names)  # one folder, as Stream Deck expects
        m = json.loads(z.read(root + "manifest.json"))
    assert m["UUID"] == PLUGIN_UUID
    assert m["Version"] == "0.13.0.0"
    assert [a["UUID"] for a in m["Actions"]] == [KEYBIND_ACTION, SEQUENCE_ACTION]
    assert [a["Name"] for a in m["Actions"]] == ["Keybinds", "Sequences"]
    assert root + m["CodePath"] in names
    # The plug-in icon must be PNG, at both sizes; the rest may be SVG.
    assert {root + m["Icon"] + ".png", root + m["Icon"] + "@2x.png"} <= names

    def image(p: str) -> bool:
        return any(root + p + ext in names for ext in (".svg", ".png"))

    assert image(m["CategoryIcon"])
    for a in m["Actions"]:
        assert image(a["Icon"])
        assert root + a["PropertyInspectorPath"] in names
        assert len(a["States"]) == 1 and image(a["States"][0]["Image"])
        folder = a["States"][0]["Image"].rsplit("/", 1)[0]
        for extra in ("key-off", "key-named", "key-named-off"):  # set by bin/plugin.js
            assert root + f"{folder}/{extra}.svg" in names
    assert root + "ui/fonts/Lato-Regular.ttf" in names
    assert root + "ui/fonts/Lato-OFL.txt" in names  # the font license travels with it
    assert not any("/logs/" in n for n in names)


def test_installed_version_reads_stream_decks_copy(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert plugin.installed_version() is None
    folder = plugin.installed_dir()
    folder.mkdir(parents=True)
    (folder / "manifest.json").write_text(json.dumps({"Version": plugin.plugin_version()}))
    assert not plugin.is_older(plugin.installed_version())
    (folder / "manifest.json").write_text(json.dumps({"Version": "0.1.0.0"}))
    assert plugin.is_older(plugin.installed_version())
    (folder / "manifest.json").write_text(json.dumps({"Version": "99.0.0.10"}))
    assert not plugin.is_older(plugin.installed_version())  # 10 > 9, not "1" < "9"


# -- what a button can pick -------------------------------------------------------------------


def test_catalog_lists_pressable_keybinds_in_both_views(service):
    off = add_sequence(service, "Off One", enabled=False)
    loose = add_sequence(service, "Loose")
    grouped = add_sequence(service, "Landing", "Flight")
    service.commands.add(GEAR, ["landing gear"]).bind_choice = None
    data = link.catalog(service)
    items = data["keybinds"]["items"]
    assert items[GEAR] == {"name": "Landing Gear (Toggle)", "keys": "Left Alt + G"}
    unpressable = [a.id for a in service.index.actions if not service.voice_binds(a)]
    assert unpressable and not set(unpressable) & set(items)  # joystick-only, unbound, axes
    views = data["keybinds"]["views"]
    for view in ("categorized", "in_game"):
        ids = [i for g in views[view] for i in g["ids"]]
        assert sorted(ids) == sorted(items)  # every keybind, once, in each view
    names = [g["name"] for g in views["categorized"]]
    assert names == sorted(names, key=lambda n: (n == "Other", n.lower()))
    in_game = [a.id for a in service.index.actions if a.id in items]
    assert [i for g in views["in_game"] for i in g["ids"]] == in_game  # the game's order
    seqs = data["sequences"]
    assert seqs["groups"] == [
        {"name": "", "ids": [off.id, loose.id]},
        {"name": "Flight", "ids": [grouped.id]},
    ]
    assert seqs["items"][off.id] == {"name": "Off One", "on": False}
    assert data["ready"] and data["view"] == "categorized"
    assert link.catalog(service)["rev"] == data["rev"]
    grouped.name = "Landing Prep"
    assert link.catalog(service)["rev"] != data["rev"]  # a rename shows up on the key


def test_run_presses_keybinds_and_sequences_like_voice(service):
    p = service.pipeline
    sender = p.sender
    assert link.run(service, "keybind", GEAR) is None
    p.run_job(p._exec_q.get_nowait())
    assert "down g" in sender.sequence() and "up g" in sender.sequence()
    assert p.activity.entries[-1].transcript == link.SOURCE  # Diagnostics says where from
    seq = add_sequence(service, "Gear")
    assert link.run(service, "sequence", seq.id) is None
    assert service.pipeline.feedback.played == []  # no reply: the key press is the answer
    seq.enabled = False
    assert link.run(service, "sequence", seq.id) == link.OFF_SEQUENCE
    assert link.run(service, "sequence", "gone") == link.GONE_SEQUENCE
    assert link.run(service, "keybind", unpressable(service)) is not None
    service.pipeline = None
    assert link.run(service, "keybind", GEAR) == link.NOT_READY


def unpressable(service) -> str:
    return next(a.id for a in service.index.actions if not service.voice_binds(a))


# -- the link ---------------------------------------------------------------------------------


def call(port, path, token=None, body=None, headers=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method="POST" if body else "GET")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    data = json.dumps(body).encode() if body else None
    try:
        with urllib.request.urlopen(req, data, timeout=5) as res:  # noqa: S310 - our own link
            return res.status, json.loads(res.read())
    except urllib.error.HTTPError as exc:
        return exc.code, None


def test_link_answers_only_the_plugin(service):
    service.config["streamdeck"]["enabled"] = True
    service.apply_streamdeck()
    lk = service.streamdeck
    info = json.loads(lk.path.read_text(encoding="utf-8"))
    port, token = info["port"], info["token"]
    assert not lk.connected()
    assert call(port, "/v1/catalog")[0] == 403  # no token
    assert call(port, "/v1/catalog", "wrong")[0] == 403
    origin = {"Origin": "https://example.com"}
    assert call(port, "/v1/catalog", token, headers=origin)[0] == 403  # a web page
    assert call(port, "/v1/catalog", token, headers={"Host": "evil.example"})[0] == 403
    code, data = call(port, "/v1/catalog", token)
    assert code == 200 and GEAR in data["keybinds"]["items"] and lk.connected()
    code, same = call(port, f"/v1/catalog?rev={data['rev']}", token)
    assert same == {"rev": data["rev"], "same": True, "ready": True, "note": ""}
    code, ran = call(port, "/v1/run", token, {"kind": "keybind", "id": GEAR})
    assert ran == {"ok": True, "reason": ""}
    code, ran = call(port, "/v1/run", token, {"kind": "sequence", "id": "gone"})
    assert ran == {"ok": False, "reason": link.GONE_SEQUENCE}
    assert call(port, "/v1/run", token, {"kind": "keybind"})[0] == 400
    service.config["streamdeck"]["enabled"] = False
    service.apply_streamdeck()
    assert service.streamdeck is None and not lk.path.exists()  # its file goes with it


def test_link_leaves_a_newer_link_file_alone(service):
    lk = link.StreamDeckLink(service)
    assert lk.start() is None
    lk.path.write_text(json.dumps({"port": 1, "token": "someone else"}), encoding="utf-8")
    lk.stop()
    assert lk.path.exists()


# -- Settings › Stream Deck ---------------------------------------------------------------------


@pytest.fixture
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_settings_page_installs_and_turns_buttons_on(service, qapp, tmp_path, monkeypatch):
    from dudecmd.ui.settings import SettingsDialog

    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    opened = []
    monkeypatch.setattr(plugin.os, "startfile", opened.append, raising=False)
    d = SettingsDialog(service, start_page="Stream Deck")
    assert d.current_page() == "Stream Deck"
    assert not d.sd_enabled.isChecked()
    assert d.sd_status.text() == "Off"
    assert d.sd_plugin_row.hint() in (
        "Not installed yet.",
        "Stream Deck isn't installed on this PC.",
    )
    d.sd_install.click()
    assert opened == [str(plugin.package_path())] and plugin.package_path().is_file()
    assert d.sd_enabled.isChecked() and service.config["streamdeck"]["enabled"]
    assert service.streamdeck is not None and service.streamdeck.running  # on straight away
    assert d.sd_note.isVisible() or not d.isVisible()
    d._sd_refresh()
    assert d.sd_status.text() == "Waiting for Stream Deck"
    service.streamdeck.seen()
    d._sd_refresh()
    assert d.sd_status.text() == "Connected"
    assert d.result_config()["streamdeck"] == {"enabled": True}
    d.sd_enabled.setChecked(False)
    d.accept()
    assert service.streamdeck is None
    d.deleteLater()


def test_stream_deck_is_off_until_turned_on():
    from dudecmd.store.config import DEFAULTS

    assert DEFAULTS["streamdeck"] == {"enabled": False}


def test_the_plug_in_file_goes_in_its_own_folder_beside_the_app(tmp_path, monkeypatch):
    from dudecmd.streamdeck import plugin

    monkeypatch.delenv("DUDECMD_HOME", raising=False)
    monkeypatch.setattr(plugin, "_base", lambda: tmp_path / "app")
    (tmp_path / "app").mkdir()
    assert plugin.package_path() == tmp_path / "app" / plugin.PLUGIN_DIR / plugin.FILE_NAME
    ran = []
    monkeypatch.setattr(plugin, "build", lambda: plugin.package_path())
    monkeypatch.setattr(plugin.subprocess, "Popen", ran.append)
    path = plugin.show_file()
    # Quoted after the comma: Explorer opens Documents instead when a path with a space
    # comes quoted as a whole.
    assert ran == [f'explorer /select,"{path}"']

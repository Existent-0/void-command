"""Settings dialog. Works on a copy of the config; OK applies it through the service."""

from __future__ import annotations

import copy
import os
import random
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from dudecmd import system
from dudecmd.service import VoiceService
from dudecmd.store.config import parse_wake_phrases, talk_mode
from dudecmd.store.files import data_root, user_files_root
from dudecmd.triggers.joystick import trigger_label
from dudecmd.ui.sets import sets_dir
from dudecmd.ui.widgets.common import (
    PALETTE,
    FitScroll,
    LevelMeter,
    QtCall,
    label,
    note,
    row,
    run_in_thread,
)
from dudecmd.ui.widgets.rows import set_icon
from dudecmd.ui.widgets.settings_nav import SettingsNav
from dudecmd.ui.widgets.triggers import (
    SIDE_BUTTON_WIDTH,
    HotkeyField,
    TriggerDialog,
    TriggerList,
)

__all__ = ["DEFAULT", "TIER_TEXT", "SettingsDialog", "TriggerDialog"]

DEFAULT = "System default"

PTT, OPEN, VOICE = "ptt", "open", "voice"
PTT_TEXT = "Hold your push-to-talk key while you speak. Nothing else you say can set off a command."
OPEN_TEXT = (
    "Void Command listens all the time and runs any command it's sure about, so you never "
    "touch a key."
)
VOICE_TEXT = (
    "Say a wake phrase like “computer” before each command, and Void Command ignores "
    "everything else. Optionally supports push-to-talk for commands on demand."
)
TIER_TEXT = {
    "light": "Light – fastest, recommended",
    "standard": "Standard – a little more accurate, a little slower",
    "accurate": "Accurate – slowest, best on a strong CPU",
}
SAMPLE_CLIPS = (
    ("confirmed", "Confirmed"),
    ("repeat", "Say Again"),
    ("unavailable", "No Keybind"),
    ("aborted", "Aborted"),
)
SENS_TEXT = {
    "strict": "Strict – fewer wrong commands, more “say again”",
    "normal": "Normal",
    "loose": "Loose – recommended, accepts relaxed speech",
}


def page(title: str, subtitle: str = "") -> tuple[QWidget, QVBoxLayout]:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(20, 14, 20, 16)
    lay.setSpacing(10)
    lay.addWidget(label(title, "title"))
    if subtitle:
        lay.addWidget(label(subtitle, "subtitle", wrap=True))
    return w, lay


def scrolled(w: QWidget) -> QScrollArea:
    """A settings page that scrolls instead of squeezing when the dialog is small."""
    area = FitScroll()
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.viewport().setObjectName("settingsViewport")
    w.setObjectName("settingsPage")
    area.setStyleSheet("QScrollArea, #settingsViewport, #settingsPage { background: transparent; }")
    area.setWidget(w)
    return area


def fit_devices(box: QComboBox) -> None:
    """A device list sized for a normal name, not the longest one, so a long device name
    can't make Settings wider. The open list is still wide enough to read every name."""
    box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    box.setMinimumContentsLength(28)
    box.view().setMinimumWidth(box.view().sizeHintForColumn(0) + 24)
    box.setToolTip(box.currentText())
    box.currentTextChanged.connect(box.setToolTip)


KEY_LIST_HEIGHT = 70
# The longest section name in the sidebar, so it's wide enough before every page is built
# (and doesn't widen as they arrive).
WIDEST_SECTION = "Reading and Getting Around"


LABEL_W = 170  # one label column on every Settings page, so all the fields line up
NUMBER_W = 240  # number boxes are this wide everywhere


class Form(QFormLayout):
    """Label on the left, control on the right: the same label width, spacing and
    vertical centring on every page. Number boxes get one fixed width."""

    def __init__(self) -> None:
        super().__init__()
        self.setHorizontalSpacing(16)
        self.setVerticalSpacing(8)
        self.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

    def addRow(self, text, field=None):  # noqa: N802 - Qt name
        if not isinstance(text, str) or field is None:
            return super().addRow(text, field) if field is not None else super().addRow(text)
        from PySide6.QtWidgets import QAbstractSpinBox

        if isinstance(field, QAbstractSpinBox) and field.maximumWidth() > NUMBER_W:
            field.setFixedWidth(NUMBER_W)
        name = label(text)
        name.setFixedWidth(LABEL_W)
        h = field.sizeHint().height()
        name.setMinimumHeight(max(h, name.sizeHint().height()))
        name.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        return super().addRow(name, field)


def form_layout() -> Form:
    """Label on the left, control on the right, the same spacing on every page."""
    return Form()


def side_buttons(main: QWidget, *buttons: QPushButton) -> QHBoxLayout:
    """A list or box with its buttons stacked on the right, all the same width."""
    h = QHBoxLayout()
    h.setSpacing(10)
    h.addWidget(main, 1)
    v = QVBoxLayout()
    v.setSpacing(6)
    for b in buttons:
        b.setFixedWidth(SIDE_BUTTON_WIDTH)
        v.addWidget(b)
    v.addStretch(1)
    h.addLayout(v)
    return h


def card(title: str, text: str = "") -> tuple[QFrame, QVBoxLayout]:
    """A boxed group on a settings page: bold title, short explanation, then controls."""
    box = QFrame()
    box.setObjectName("card")
    lay = QVBoxLayout(box)
    lay.setContentsMargins(16, 12, 16, 14)
    lay.setSpacing(8)
    lay.addWidget(label(title, "cardTitle"))
    if text:
        lay.addWidget(label(text, "muted", wrap=True))
    return box, lay


def fold_card(title: str, text: str = "") -> tuple[QFrame, QVBoxLayout]:
    """A card that folds down to its title when the current mode doesn't use it.

    The title row holds a short note saying when it's used and a button to look inside
    anyway. Everything else lives in the body, which is what folds away."""
    from PySide6.QtWidgets import QToolButton

    box = QFrame()
    box.setObjectName("card")
    outer = QVBoxLayout(box)
    outer.setContentsMargins(16, 12, 16, 12)
    outer.setSpacing(8)
    head = QHBoxLayout()
    head.setSpacing(10)
    head.addWidget(label(title, "cardTitle"))
    note = label("", "cardUnused")
    note.setVisible(False)
    head.addWidget(note)
    head.addStretch(1)
    more = QToolButton()
    more.setObjectName("cardMore")
    more.setCheckable(True)
    more.setText("Show")
    more.setVisible(False)
    head.addWidget(more)
    outer.addLayout(head)
    body = QWidget()
    body.setObjectName("cardBody")
    lay = QVBoxLayout(body)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(8)
    if text:
        lay.addWidget(label(text, "muted", wrap=True))
    outer.addWidget(body)

    def peek(on: bool) -> None:
        body.setVisible(on)
        more.setText("Hide" if on else "Show")

    more.toggled.connect(peek)
    box._fold = (note, more, body)  # type: ignore[attr-defined]
    return box, lay


def set_in_use(box: QFrame, on: bool, why: str) -> None:
    """Fold a card the current mode doesn't use down to its title, with a note saying
    when it is used. Show opens it up again to read (still dimmed, and switched off)."""
    from PySide6.QtWidgets import QGraphicsOpacityEffect

    note, more, body = box._fold  # type: ignore[attr-defined]
    was = box.property("inUse")
    note.setText(why)
    note.setVisible(not on)
    more.setVisible(not on)
    body.setEnabled(on)
    if on:
        more.setChecked(False)
        body.setVisible(True)
        box.setGraphicsEffect(None)
    else:
        if was is not False:  # just stopped being used: fold it
            more.setChecked(False)
            body.setVisible(False)
        if not isinstance(box.graphicsEffect(), QGraphicsOpacityEffect):
            fade = QGraphicsOpacityEffect(box)
            fade.setOpacity(0.6)
            box.setGraphicsEffect(fade)
    box.setProperty("inUse", on)


class SettingsDialog(QDialog):
    def __init__(self, service: VoiceService, parent=None, start_page: str | None = None) -> None:
        super().__init__(parent)
        self.service = service
        self.cfg = copy.deepcopy(service.config)
        self.arrange_overlay = False  # the Arrange Overlay button closed the dialog
        self.arrange_message_overlay = False  # ...or Arrange Message Overlay did
        self._rng = random.SystemRandom()  # sample buttons: OS randomness
        self._player = None
        self.setWindowTitle("Settings")
        # Wide enough for every page from the start, since the pages that aren't open yet
        # are built later and would otherwise widen the window as they arrive. Bigger text
        # needs more room.
        from dudecmd.ui.access import TEXT_SIZES, access

        factor = TEXT_SIZES.get(access(self.cfg).get("text_size", "normal"), 1.0)
        width = round(920 + (factor - 1.0) * 400)
        screen = (parent.screen() if parent is not None else None) or self.screen()
        if screen is not None:
            width = min(width, screen.availableGeometry().width() - 40)
        self.resize(width, 680)
        outer = QVBoxLayout(self)
        body = QHBoxLayout()
        self.nav = SettingsNav()
        self.nav.setFixedWidth(180)
        self.stack = QStackedWidget()
        body.addWidget(self.nav)
        body.addWidget(self.stack, 1)
        outer.addLayout(body, 1)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setObjectName("primary")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)
        self.pages: dict[str, int] = {}
        from dudecmd.ui.access_page import AccessPage

        self.access_page = AccessPage(self)
        # Only the page you open is built straight away; the rest follow one at a time
        # once the window is up, or the moment you click one. (Styling every widget of
        # every page up front made Settings slow to open.)
        self._builders = [
            ("General", self._general),
            ("Dictation", self._dictation),
            ("Audio", self._audio),
            ("Keybinds", self._keybinds),
            ("Preferences", self._preferences),
            ("Game", self._game),
            ("Vocal Feedback", self._feedback),
            ("Overlay", self._overlay),
            ("Accessibility", self.access_page.build),
        ]
        self._built: set[int] = set()
        for i, (name, _build) in enumerate(self._builders):
            self.pages[name] = i
            self.stack.addWidget(QWidget())  # a stand-in until the page is built
            self.nav.addItem(name)
        # Wide enough for the longest page name at any text size, never a sideways bar.
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.ensurePolished()
        from dudecmd.ui.access import reduce_motion

        if reduce_motion(self.cfg):
            self.nav.slide_ms = 0
        start = self.pages.get(start_page or "", 0)
        self.build_page(start)
        self.nav.prepare = self.build_page
        self.nav.currentRowChanged.connect(self._open_page)
        self.nav.setCurrentRow(start)
        self._fill = QTimer(self)  # started once the window is on screen
        self._fill.setInterval(10)
        self._fill.timeout.connect(self._build_next)
        # Windows shows a new window as a blank white box until its first frame is drawn,
        # and styling the first page takes a moment. So the window stays see-through until
        # that frame is ready, then fades in.
        self._shown = False
        self._fade = None
        self.setWindowOpacity(0.0)
        self._ready = True

    def showEvent(self, e) -> None:  # noqa: N802 - Qt override
        super().showEvent(e)
        if not self._shown:
            self._shown = True
            QTimer.singleShot(0, self._reveal)

    def _reveal(self) -> None:
        from PySide6.QtCore import QEasingCurve, QPropertyAnimation

        from dudecmd.ui.access import reduce_motion

        self.repaint()  # the first frame, drawn now while nobody can see it
        if reduce_motion(self.cfg):
            self.setWindowOpacity(1.0)
        else:
            self._fade = QPropertyAnimation(self, b"windowOpacity", self)
            self._fade.setDuration(120)
            self._fade.setStartValue(0.0)
            self._fade.setEndValue(1.0)
            self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
            # The other pages are built once the fade is done, so it never stutters.
            self._fade.finished.connect(self._fill.start)
            self._fade.start()
            # Never left invisible, whatever happens to the fade.
            QTimer.singleShot(400, self, self._opaque)
            return
        self._fill.start()

    def _opaque(self) -> None:
        self.setWindowOpacity(1.0)
        if not self._fill.isActive() and len(self._built) < len(self._builders):
            self._fill.start()

    # -- pages, built as they're needed --
    def build_page(self, row: int) -> None:
        if row in self._built:
            return
        self._built.add(row)
        name, build = self._builders[row]
        if name == "Keybinds":
            self.build_page(self.pages["Dictation"])  # shares the push-to-talk keys
        area = scrolled(build())
        old = self.stack.widget(row)
        self.stack.insertWidget(row, area)
        self.stack.removeWidget(old)
        old.deleteLater()
        self.nav.add_page_sections(self.stack, row)
        if name == "Dictation":
            self._show_mode()  # the sidebar now has its sections to tidy
        self._fit_nav()

    def ensure_all(self) -> None:
        """Build every page (before reading the settings back, for example)."""
        for r in range(len(self._builders)):
            self.build_page(r)
        if hasattr(self, "_fill"):
            self._fill.stop()

    def _build_next(self) -> None:
        left = [r for r in range(len(self._builders)) if r not in self._built]
        if not left:
            self._fill.stop()
            return
        self.build_page(left[0])

    def _open_page(self, row: int) -> None:
        self.build_page(row)
        self.stack.setCurrentIndex(row)

    def _fit_nav(self) -> None:
        from dudecmd.ui.widgets.settings_nav import ARROW_W

        fm = self.nav.fontMetrics()
        longest = max(
            [
                fm.horizontalAdvance(self.nav.item(i).text())
                + (ARROW_W if self.nav.sections(i) else 0)
                for i in range(self.nav.count())
            ]
            + [
                fm.horizontalAdvance(t) + self.nav.indentation()
                for i in range(self.nav.count())
                for t in [*self.nav.sections(i), WIDEST_SECTION]
            ]
        )
        width = max(200, longest + 40)
        if width > self.nav.maximumWidth():  # only ever widens, never jumps back
            self.nav.setFixedWidth(width)

    def __getattr__(self, name: str):
        # A setting on a page that isn't built yet: build the rest, then look again.
        d = self.__dict__
        if name.startswith("__") or not d.get("_ready") or len(d["_built"]) == len(d["_builders"]):
            raise AttributeError(name)
        self.ensure_all()
        return getattr(self, name)

    # -- Game --
    def _game(self) -> QWidget:
        w, lay = page(
            "Game",
            "Add your Star Citizen LIVE folder (the one with Data.p4k), and PTU too if you play "
            "it. Keybinds refresh on their own when you change them in the game.",
        )
        box, bl = card("Game Folders")
        self.channels = QListWidget()
        self.channels.setMaximumHeight(110)
        for ch in self.cfg["channels"]:
            self.channels.addItem(ch)
        add = QPushButton("Add Folder…")
        add.clicked.connect(self._add_channel)
        rm = QPushButton("Remove")
        rm.clicked.connect(self._remove_channel)
        bl.addLayout(side_buttons(self.channels, add, rm))
        self.active = QComboBox()
        self._fill_active()
        form = form_layout()
        form.addRow("Active folder", self.active)
        bl.addLayout(form)
        lay.addWidget(box)

        box, bl = card("Keybinds")
        idx = self.service.index
        info = (
            f"{len(idx.actions)} actions loaded from {idx.channel}."
            if idx.actions
            else "Your keybinds haven't been loaded yet."
        )
        if self.service.index_error:
            info = f"Couldn't read your keybinds: {self.service.index_error}"
        self.game_info = label(info, "muted", wrap=True)
        for wmsg in idx.warnings:
            self.game_info.setText(self.game_info.text() + f"\n⚠ {wmsg}")
        bl.addWidget(self.game_info)
        reload = QPushButton("Refresh Binds Now")
        reload.clicked.connect(self._reload)
        bl.addLayout(row(reload))
        lay.addWidget(box)
        lay.addStretch(1)
        return w

    def _fill_active(self) -> None:
        self.active.clear()
        for i in range(self.channels.count()):
            self.active.addItem(self.channels.item(i).text())
        if self.cfg.get("active_channel"):
            i = self.active.findText(self.cfg["active_channel"])
            if i >= 0:
                self.active.setCurrentIndex(i)

    def _add_channel(self) -> None:
        from dudecmd.importer.channel import LIVE_HINT, resolve_channel, validate_channel

        folder = QFileDialog.getExistingDirectory(
            self, "Pick the LIVE folder (…\\StarCitizen\\LIVE)"
        )
        if not folder:
            return
        folder = resolve_channel(Path(folder))
        v = validate_channel(folder)
        if not v.ok:
            self.game_info.setText(v.errors[0] + " " + LIVE_HINT)
            return
        folder = str(Path(folder))
        if not self.channels.findItems(folder, Qt.MatchFlag.MatchExactly):
            self.channels.addItem(folder)
        self._fill_active()
        self.active.setCurrentText(folder)

    def _remove_channel(self) -> None:
        for it in self.channels.selectedItems():
            self.channels.takeItem(self.channels.row(it))
        self._fill_active()

    def _reload(self) -> None:
        self.game_info.setText("Refreshing your keybinds…")
        ch = self.active.currentText() or None

        def done(index, err):
            if err:
                self.game_info.setText(f"Couldn't read your keybinds: {err}")
            else:
                self.game_info.setText(f"{len(index.actions)} actions loaded from {index.channel}.")

        run_in_thread(lambda: self.service.import_index(ch), done)

    @staticmethod
    def _select(combo: QComboBox, value) -> None:
        if value is None:
            combo.setCurrentIndex(0)
            return
        i = combo.findData(value)
        if i < 0:
            for j in range(combo.count()):
                if combo.itemData(j) and value.lower() in str(combo.itemData(j)).lower():
                    i = j
                    break
        if i < 0:
            combo.addItem(f"{value} (not connected)", value)
            i = combo.count() - 1
        combo.setCurrentIndex(i)

    def _bench(self) -> None:
        from dudecmd.speech.benchmark import SLOW_MS, load_wav, sample_path

        if self.service.pipeline is None:
            self.bench_result.setText("The speech model is still loading.")
            return
        audio = load_wav(sample_path())
        self.bench_result.setText("Testing, this takes a few seconds…")
        times: list[float] = []

        self._qt = QtCall()

        def got(t, _m):
            times.append(t.decode_ms)
            if len(times) < 3:
                self.service.pipeline.probe(audio, got)
                return
            best = min(times)
            ok = best <= SLOW_MS
            tier = self.service.engine.tier
            msg = f"The {tier.title()} model takes about {best:.0f} ms per command. " + (
                "That's nice and quick."
                if ok
                else "That's on the slow side, so the Light model may feel better."
            )
            self._qt.call(lambda: self.bench_result.setText(msg))

        self.service.pipeline.probe(audio, got)

    # -- Vocal Feedback --
    def _feedback(self) -> QWidget:
        from dudecmd.feedback.custom import is_custom
        from dudecmd.feedback.packs import discover_packs
        from dudecmd.ui.widgets.voice_gallery import VoiceGallery

        w, lay = page(
            "Vocal Feedback",
            "Void Command can answer out loud, so you know a command landed without looking away"
            " from the game.",
        )
        fb = self.cfg["feedback"]
        box, bl = card(
            "Voice",
            "Pick the voice that answers you. The play button on each one lets you hear it first.",
        )
        self.pack = VoiceGallery()
        self._packs = {pk.name: pk for pk in discover_packs()}
        self.pack.set_voices(list(self._packs.values()), is_custom)
        self.pack.set_current(fb["pack"], quiet=True)
        self.pack.play.connect(lambda name: self._sample("confirmed", name))
        bl.addWidget(self.pack)
        form = form_layout()
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(int(fb["volume"] * 100))
        form.addRow("Volume", self.volume)
        # Hear the voice right here, next to where you pick it.
        buttons = []
        for clip, text in SAMPLE_CLIPS:
            b = QPushButton(text)
            b.setProperty("small", True)
            set_icon(b, "play")
            b.setToolTip("Plays one of this voice's lines for that moment, picked at random.")
            b.clicked.connect(lambda _=False, c=clip: self._sample(c))
            buttons.append(b)
        form.addRow("Listen", row(*buttons, spacing=6))
        # "Didn't catch that" at its own volume (Accessibility): louder or quieter.
        self.repeat_volume = QSlider(Qt.Orientation.Horizontal)
        self.repeat_volume.setRange(0, 100)
        rv = fb.get("repeat_volume")
        self.repeat_same = QCheckBox("Same as Volume")
        self.repeat_same.setChecked(rv is None)
        self.repeat_volume.setValue(int((fb["volume"] if rv is None else rv) * 100))
        self.repeat_volume.setEnabled(rv is not None)
        self.repeat_same.toggled.connect(lambda on: self.repeat_volume.setEnabled(not on))
        self.repeat_volume.setToolTip(
            "How loud “didn't catch that” and “no keybind” are, so a miss stands out."
        )
        rv_row = QHBoxLayout()
        rv_row.setSpacing(12)
        rv_row.addWidget(self.repeat_volume, 1)
        rv_row.addWidget(self.repeat_same)
        form.addRow("“Say again” volume", rv_row)
        bl.addLayout(form)
        self.pack_info = note()
        bl.addWidget(self.pack_info)
        self.sample_info = label("", "muted")
        self.sample_info.setVisible(False)
        bl.addWidget(self.sample_info)
        lay.addWidget(box)

        box, bl = card(
            "Custom Voices",
            "Make a voice from your own recordings or sound clips. It shows up with the voices"
            " above and in the Command Editor.",
        )
        self.make_voice = QPushButton("Make a Voice…")
        self.make_voice.setObjectName("primary")
        self.make_voice.clicked.connect(lambda: self._edit_voice(None))
        self.edit_voice = QPushButton("Edit…")
        self.edit_voice.clicked.connect(
            lambda: self._edit_voice(self._packs.get(self.pack.current() or ""))
        )
        self.delete_voice = QPushButton("Delete")
        self.delete_voice.setObjectName("danger")
        self.delete_voice.clicked.connect(self._delete_voice)
        for b in (self.make_voice, self.edit_voice, self.delete_voice):
            b.setProperty("small", True)
        bl.addLayout(row(self.make_voice, self.edit_voice, self.delete_voice, spacing=6))
        self.own_hint = label(
            "Pick one of your voices above to edit or delete it.", "muted", wrap=True
        )
        bl.addWidget(self.own_hint)
        lay.addWidget(box)

        box, bl = card("When to Speak", "Turn each reply on or off on its own.")
        self.confirmed_on = QCheckBox("When a command is recognized")
        self.confirmed_on.setChecked(fb["confirmed_on"])
        self.aborted_on = QCheckBox("When a sequence or hold is aborted")
        self.aborted_on.setChecked(fb["aborted_on"])
        self.repeat_on = QCheckBox("When a command isn't understood")
        self.repeat_on.setChecked(fb["repeat_on"])
        self.unavailable_on = QCheckBox("When a command has no keybind")
        self.unavailable_on.setChecked(fb["unavailable_on"])
        for box_ in (self.confirmed_on, self.aborted_on, self.repeat_on, self.unavailable_on):
            bl.addWidget(box_)
        lay.addWidget(box)
        lay.addStretch(1)
        self.pack.changed.connect(self._pack_changed)
        self._pack_changed()
        return w

    def _reload_packs(self, select: str | None = None) -> None:
        from dudecmd.feedback.custom import is_custom
        from dudecmd.feedback.packs import discover_packs

        keep = select or self.pack.current()
        self._packs = {pk.name: pk for pk in discover_packs()}
        self.pack.set_voices(list(self._packs.values()), is_custom)
        self.pack.set_current(keep, quiet=True)
        self._pack_changed()

    def _edit_voice(self, pack) -> None:
        from dudecmd.ui.voice_editor import VoiceEditor

        dlg = VoiceEditor(self, pack)
        if dlg.exec() and dlg.saved_name:
            self._reload_packs(dlg.saved_name)

    def _delete_voice(self) -> None:
        from dudecmd.feedback.custom import VoiceError, delete_voice

        pk = self._packs.get(self.pack.current() or "")
        if pk is None:
            return
        sure = QMessageBox.question(
            self,
            "Delete Voice",
            f"Delete the “{pk.name}” voice? Its sounds are removed for good, and commands "
            "set to use it go back to your main voice.",
        )
        if sure != QMessageBox.StandardButton.Yes:
            return
        try:
            delete_voice(pk)
        except (VoiceError, OSError) as exc:
            QMessageBox.warning(self, "Delete Voice", str(exc))
            return
        self._reload_packs()

    def _pack_changed(self, *_args) -> None:
        from dudecmd.feedback.custom import is_custom

        pk = self._packs.get(self.pack.current() or "")
        mine = pk is not None and is_custom(pk)
        self.edit_voice.setEnabled(mine)
        self.delete_voice.setEnabled(mine)
        self.own_hint.setVisible(not mine)
        if pk is None:
            self.pack_info.setText("")
            return
        n = sum(len(v) for v in pk.clips.values())
        what = "lines" if pk.captions else "sounds"
        self.pack_info.setText(
            f"{pk.name} has {n} {what}, and a different one plays each time. The Listen "
            "buttons play one for each moment."
        )
        self.sample_info.setText("")
        self.sample_info.setVisible(False)

    def _sample(self, clip: str, voice: str | None = None) -> None:
        """Play a random line from one group, of the picked voice or `voice`. Uses the OS
        random source, and never the line that just played (unless the group has only one)."""
        from dudecmd.feedback.player import FeedbackPlayer, FeedbackSettings

        pk = self._packs.get(voice or self.pack.current() or "")
        if pk is None:
            return
        files = pk.clips.get(clip) or []
        if not files:
            self.sample_info.setText("This voice doesn't have a line for that moment.")
            self.sample_info.setVisible(True)
            return
        path = pk.pick(clip, self._rng)
        if self._player is None:
            self._player = FeedbackPlayer(FeedbackSettings(None))
        self._player.settings.output_device = self.speaker.currentData()
        self._player.settings.volume = self.volume.value() / 100
        self._player.play_file(path)
        text = dict(SAMPLE_CLIPS)[clip]
        who = f"{pk.name}: " if voice else ""
        self.sample_info.setText(f"{who}{text}, line {files.index(path) + 1} of {len(files)}")
        self.sample_info.setVisible(True)

    # -- Audio --
    def _audio(self) -> QWidget:
        from dudecmd.feedback.player import list_output_devices
        from dudecmd.speech.capture import list_input_devices

        w, lay = page("Audio", "Where Void Command listens, and where its voice plays.")
        box, bl = card("Input")
        form = form_layout()
        self.mic = QComboBox()
        self.mic.addItem(DEFAULT, None)
        for d in list_input_devices():
            self.mic.addItem(d.name, d.name)
        self._select(self.mic, self.cfg["audio"]["input_device"])
        fit_devices(self.mic)
        form.addRow("Microphone", self.mic)
        self.meter = LevelMeter(lambda: self.service.mic.buffer.level if self.service.mic else 0)
        form.addRow("Input level", self.meter)
        bl.addLayout(form)
        cur = self.service.mic.opened_name if self.service.mic else ""
        now = f"Void Command is using {cur} right now. " if cur else ""
        bl.addWidget(
            label(f"{now}A new choice takes effect when you press OK.", "muted", wrap=True)
        )
        lay.addWidget(box)

        box, bl = card("Output")
        form = form_layout()
        self.speaker = QComboBox()
        self.speaker.addItem(DEFAULT, None)
        for _i, n in list_output_devices():
            self.speaker.addItem(n, n)
        self._select(self.speaker, self.cfg["audio"]["output_device"])
        fit_devices(self.speaker)
        form.addRow("Play through", self.speaker)
        bl.addLayout(form)
        bl.addWidget(label("Void Command's voice and sounds play here.", "muted", wrap=True))
        lay.addWidget(box)
        lay.addStretch(1)
        return w

    # -- Keybinds --
    def _keybinds(self) -> QWidget:
        w, lay = page(
            "Keybinds",
            "Hotkeys for Void Command itself. Keys, mouse buttons and joystick buttons all work,"
            " and they still reach the game.",
        )
        b = self.cfg["behavior"]
        box, bl = card("Push-to-Talk", "The same keys as on the Dictation page.")
        self.kb_triggers = TriggerList(self.service, self.triggers.texts(), KEY_LIST_HEIGHT)
        bl.addWidget(self.kb_triggers)
        lay.addWidget(box)

        def sync(src: TriggerList, dst: TriggerList) -> None:
            if dst.texts() != src.texts():
                dst.set_texts(src.texts())

        self.kb_triggers.changed.connect(lambda: sync(self.kb_triggers, self.triggers))
        self.triggers.changed.connect(lambda: sync(self.triggers, self.kb_triggers))

        box, bl = card(
            "Abort Sequence",
            "Stops a running sequence or hold straight away and lets go of any keys it's holding."
            " Voice Abort, on the Dictation page, lets you say “abort” instead.",
        )
        self.abort_keys = TriggerList(
            self.service, b.get("abort_hotkeys") or [], KEY_LIST_HEIGHT, add_text="Add…"
        )
        bl.addWidget(self.abort_keys)
        lay.addWidget(box)

        box, bl = card(
            "Mute",
            "Switches voice commands off until you press it again.",
        )
        self.mute_key = HotkeyField(
            self.service,
            b.get("mute_hotkey"),
            "Press the key or button that switches voice commands off and on.",
        )
        bl.addWidget(self.mute_key)
        lay.addWidget(box)

        box, bl = card(
            "Arrange Overlay",
            "Shows the overlay so you can move it, resize it and change how it looks. Press it "
            "again when you're done.",
        )
        self.overlay_key = HotkeyField(
            self.service,
            b.get("overlay_hotkey"),
            "Press the key or button that lets you arrange the overlay.",
        )
        bl.addWidget(self.overlay_key)
        lay.addWidget(box)
        self.hotkey_warn = label("", wrap=True)
        self.hotkey_warn.setStyleSheet(f"color: {PALETTE['error']};")
        self.hotkey_warn.setVisible(False)
        lay.addWidget(self.hotkey_warn)

        lay.addStretch(1)
        return w

    # -- Dictation --
    def _talk_keys(self) -> list[str]:
        return [trigger_label(t) for t in self.triggers.texts()]

    def _dictation(self) -> QWidget:
        from dudecmd.speech.engine import available_tiers
        from dudecmd.ui.widgets.discord_tip import DiscordTip, Keycap
        from dudecmd.ui.widgets.mode_card import ModeCard

        w, lay = page(
            "Dictation",
            "How you talk to Void Command, and how it hears you.",
        )
        p = self.cfg["push_to_talk"]

        # How you talk: three ways, one picked.
        box, bl = card("Dictation Method", "Your commands work the same in all three.")
        self.mode_cards = {
            PTT: ModeCard("Push-to-Talk", PTT_TEXT),
            OPEN: ModeCard("Open Mic", OPEN_TEXT),
            VOICE: ModeCard("Voice Activated", VOICE_TEXT),
        }
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        for m in self.mode_cards.values():
            self.mode_group.addButton(m)
            m.toggled.connect(lambda on: on and self._show_mode())
            bl.addWidget(m)
        lay.addWidget(box)
        # Voice Activated's own switch, on its card: push-to-talk as an override.
        self.om_ptt = QCheckBox("Enable push-to-talk override")
        self.om_ptt.setToolTip(
            "Hold your push-to-talk key to give a command without the wake phrase."
        )
        self.om_ptt.setChecked(bool(p.get("open_mic_ptt", True)))
        self.mode_cards[VOICE].add_extra(self.om_ptt)

        # Push-to-Talk.
        self.ptt_card, bl = fold_card(
            "Push-to-Talk",
            "Hold one of these while you speak. Joystick buttons work while the game has focus.",
        )
        self.triggers = TriggerList(
            self.service, self.cfg["push_to_talk"]["triggers"], KEY_LIST_HEIGHT
        )
        bl.addWidget(self.triggers)
        bl.addLayout(self.access_page.talk_form())
        self.discord_tip = DiscordTip(self._talk_keys())
        self.triggers.changed.connect(lambda: self.discord_tip.set_keys(self._talk_keys()))
        bl.addWidget(self.discord_tip)
        lay.addWidget(self.ptt_card)

        # Works however you talk, so it's never dimmed.
        box, bl = card(
            "Voice Abort",
            "Say one of these to stop a running sequence or hold, just like your Abort key. "
            "Use commas for more.",
        )
        self.voice_abort = QCheckBox("Abort with your voice")
        self.voice_abort.setChecked(bool(self.cfg["behavior"].get("voice_abort", True)))
        bl.addWidget(self.voice_abort)
        form = form_layout()
        self.abort_phrases = QLineEdit(", ".join(self.cfg["behavior"].get("abort_phrases") or []))
        self.abort_phrases.setPlaceholderText("For example: cancel, abort, abort sequence")
        form.addRow("Abort phrases", self.abort_phrases)
        self.voice_abort.toggled.connect(self.abort_phrases.setEnabled)
        self.abort_phrases.setEnabled(self.voice_abort.isChecked())
        bl.addLayout(form)
        lay.addWidget(box)

        # Open Mic and Voice Activated both listen all the time.
        self.open_card, bl = fold_card("Always Listening")
        self.open_mic_history = QCheckBox(
            "Show everything it hears on the Diagnostics page, for this session only"
        )
        self.open_mic_history.setChecked(bool(p.get("open_mic_history")))
        bl.addWidget(self.open_mic_history)
        lay.addWidget(self.open_card)

        # Voice Activated: the wake phrase.
        self.wake_card, bl = fold_card(
            "Wake Phrase", "Say one first, like “computer, landing gear”. Use commas for more."
        )
        form = form_layout()
        self.wake = QLineEdit(", ".join(p.get("wake_phrases") or []))
        self.wake.setPlaceholderText("For example: computer, hey ship")
        form.addRow("Wake phrases", self.wake)
        self.wake_grace = QSpinBox()
        self.wake_grace.setRange(2, 30)
        self.wake_grace.setSuffix(" s")
        self.wake_grace.setValue(round(float(p.get("wake_grace_s") or 6.0)))
        self.wake_grace.setToolTip(
            "After the wake phrase, or a command it didn't catch, you have this long to say "
            "the command without the wake phrase."
        )
        form.addRow("Time to try again", self.wake_grace)
        bl.addLayout(form)
        self.wake_warn = label("", wrap=True)
        self.wake_warn.setStyleSheet(f"color: {PALETTE['warning']};")
        self.wake_warn.setVisible(False)
        bl.addWidget(self.wake_warn)
        self.wake.textChanged.connect(self._check_wake)
        self._check_wake()
        lay.addWidget(self.wake_card)

        # Voice Activated: the override key, which skips the wake phrase.
        self.override_card, bl = fold_card(
            "Push-to-Talk Override",
            "Hold this key to skip the wake phrase and give a command directly, or tap it once "
            "and say the command after the tone.",
        )
        own = p.get("open_mic_triggers")
        self._om_keys: list[str] | None = list(own) if own else None
        self.om_row = QWidget()
        orl = QHBoxLayout(self.om_row)
        orl.setContentsMargins(0, 0, 0, 0)
        orl.setSpacing(10)
        self.om_key = Keycap()
        orl.addWidget(self.om_key)
        self.om_change = QPushButton("Change…")
        self.om_change.clicked.connect(self._om_pick)
        self.om_same = QPushButton("Use My Push-to-Talk Key")
        self.om_same.setToolTip("Go back to using your push-to-talk key as the override key.")
        self.om_same.clicked.connect(self._om_use_main)
        orl.addWidget(self.om_change)
        orl.addWidget(self.om_same)
        orl.addStretch(1)
        om_form = form_layout()
        om_form.addRow("Key", self.om_row)
        bl.addLayout(om_form)
        self.om_note = label("", "muted", wrap=True)
        bl.addWidget(self.om_note)
        self.om_ptt.toggled.connect(lambda _on: (self._om_refresh(), self._show_mode()))
        self.triggers.changed.connect(self._om_refresh)
        self._om_refresh()
        lay.addWidget(self.override_card)

        # How your words become a command.
        box, bl = card(
            "Speech Recognition",
            "Light and Loose suit most people.",
        )
        form = form_layout()
        self.tier = QComboBox()
        for t in available_tiers() or ["standard"]:
            self.tier.addItem(TIER_TEXT.get(t, t), t)
        self._select(self.tier, self.cfg["recognition"]["tier"])
        self.tier.setToolTip(
            "Light is quickest and handles short phrases well. Standard and Accurate catch a "
            "little more but take longer."
        )
        form.addRow("Model", self.tier)
        self.sens = QComboBox()
        for k, v in SENS_TEXT.items():
            self.sens.addItem(v, k)
        self._select(self.sens, self.cfg["recognition"]["sensitivity"])
        self.sens.setToolTip(
            "How close your words must be to one of your commands. Loose forgives small "
            "slips, and Strict asks you to repeat yourself more often."
        )
        form.addRow("Sensitivity", self.sens)
        self.fillers = QLineEdit(", ".join(self.cfg["recognition"]["fillers"]))
        form.addRow("Ignore words", self.fillers)
        bl.addLayout(form)
        bl.addWidget(
            label(
                "Ignored words are skipped, so “uh, landing gear please” still works.",
                "muted",
                wrap=True,
            )
        )
        bench = QPushButton("Run Speed Test")
        bench.setToolTip("See how quickly your PC turns speech into text with this model.")
        bench.clicked.connect(self._bench)
        self.bench_result = note(None)
        bl.addLayout(row(bench))
        bl.addWidget(self.bench_result)
        lay.addWidget(box)
        lay.addStretch(1)

        # The settings behind the mode cards: Open Mic, and a wake phrase on top of it.
        self.open_mic = QCheckBox()
        self.open_mic.setVisible(False)
        self.open_mic.setChecked(bool(p.get("open_mic")))
        self.wake_on = QCheckBox()
        self.wake_on.setVisible(False)
        self.wake_on.setChecked(talk_mode(self.cfg) == VOICE)
        self.open_mic.toggled.connect(lambda _on: self._sync_mode())
        self.wake_on.toggled.connect(lambda _on: self._sync_mode())
        self._sync_mode()
        return w

    def mode(self) -> str:
        if not self.open_mic.isChecked():
            return PTT
        return VOICE if self.wake_on.isChecked() else OPEN

    def set_mode(self, mode: str) -> None:
        self.mode_cards[mode].setChecked(True)

    def _sync_mode(self) -> None:
        """Pick the card that matches the settings, then show that mode's sections."""
        self.mode_cards[self.mode()].setChecked(True)
        self._show_mode()

    def _show_mode(self) -> None:
        picked = next(k for k, m in self.mode_cards.items() if m.isChecked())
        if picked != self.mode():
            self.open_mic.blockSignals(True)
            self.wake_on.blockSignals(True)
            self.open_mic.setChecked(picked != PTT)
            self.wake_on.setChecked(picked == VOICE)
            self.open_mic.blockSignals(False)
            self.wake_on.blockSignals(False)
        # Every section stays on the page; the ones this mode doesn't use are dimmed.
        set_in_use(self.ptt_card, picked != OPEN, "Not used with Open Mic.")
        set_in_use(self.open_card, picked != PTT, "Only used with Open Mic and Voice Activated.")
        set_in_use(self.wake_card, picked == VOICE, "Only used with Voice Activated.")
        self.om_ptt.setVisible(picked == VOICE)
        set_in_use(
            self.override_card,
            picked == VOICE and self.om_ptt.isChecked(),
            "Only used with Voice Activated."
            if picked != VOICE
            else "Tick Enable push-to-talk override above to use it.",
        )

    def _om_refresh(self) -> None:
        """The override key: the push-to-talk key unless it has one of its own."""
        main = self.triggers.texts()
        keys = self._om_keys or main
        self.om_key.set_text(trigger_label(keys[0]) if keys else "")
        self.om_key.setVisible(bool(keys))
        on = self.om_ptt.isChecked()
        for wdg in (self.om_row, self.om_note):
            wdg.setEnabled(on)
        self.om_same.setVisible(bool(self._om_keys))
        if self._om_keys:
            usual = ", ".join(trigger_label(t) for t in main) or "not set"
            self.om_note.setText(
                f"This key is only used in Voice Activated. Your push-to-talk key is still {usual}."
            )
        elif main:
            self.om_note.setText(
                "This is your push-to-talk key. Click Change… to use a different one here."
            )
        else:
            self.om_note.setText("No key is set yet. Click Change… to pick one.")

    def _om_use_main(self) -> None:
        self._om_keys = None
        self._om_refresh()

    def _om_pick(self) -> None:
        dlg = TriggerDialog(
            self,
            "Override Key",
            "Press the key or button you want to hold to skip the wake phrase.",
        )
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.result_text:
            return
        self.set_open_mic_key(dlg.result_text)

    def set_open_mic_key(self, text: str, choice: str | None = None) -> None:
        """Use text as the override key. If it isn't the usual push-to-talk key, ask: a
        separate key just for Voice Activated, or the new push-to-talk key everywhere?
        (choice "separate" / "everywhere" skips the question, for tests.)"""
        main = self.triggers.texts()
        if not main or text in main:  # nothing to keep apart: it is the push-to-talk key
            if not main:
                self.triggers.add_text(text)
            self._om_keys = None
            self._om_refresh()
            return
        if choice is None:
            choice = self._ask_separate(text, main)
        if choice == "separate":
            self._om_keys = [text]
        elif choice == "everywhere":
            for _ in range(self.triggers.list.count()):
                self.triggers.list.takeItem(0)
            self.triggers.add_text(text)
            self._om_keys = None
        self._om_refresh()

    def _ask_separate(self, text: str, main: list[str]) -> str:
        new = trigger_label(text)
        usual = ", ".join(trigger_label(t) for t in main)
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Use a Separate Key?")
        box.setText(f"Use {new} as a separate override key?")
        box.setInformativeText(
            f"Your push-to-talk key is {usual}.\n\n"
            f"Separate Key: {new} becomes your override key in Voice Activated, and {usual} "
            "stays your push-to-talk key.\n\n"
            f"Use Everywhere: {new} replaces {usual} as your push-to-talk key and your "
            "override key."
        )
        sep = box.addButton("Separate Key", QMessageBox.ButtonRole.AcceptRole)
        every = box.addButton("Use Everywhere", QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(sep)
        box.exec()
        clicked = box.clickedButton()
        return "separate" if clicked is sep else "everywhere" if clicked is every else ""

    def _hotkey_clash(self) -> str:
        """A hotkey can't also be push-to-talk or the other hotkey."""
        ptt = set(self.triggers.texts()) | set(self._om_keys or [])
        aborts, m = self.abort_keys.texts(), self.mute_key.value()
        o = self.overlay_key.value()
        for v in aborts:
            if v in ptt:
                return f"Abort key {trigger_label(v)} is also a push-to-talk trigger."
            if v == m:
                return f"{trigger_label(v)} can't be both an Abort key and the Mute key."
            if v == o:
                return f"{trigger_label(v)} can't be both an Abort key and the Overlay key."
        if m and m in ptt:
            return f"Mute key {trigger_label(m)} is also a push-to-talk trigger."
        if o and o in ptt:
            return f"Overlay key {trigger_label(o)} is also a push-to-talk trigger."
        if o and o == m:
            return f"{trigger_label(o)} can't be both the Mute key and the Overlay key."
        return ""

    # -- Overlay --
    def _overlay(self) -> QWidget:
        from dudecmd.ui.overlay import FONT_RANGE, SHOW_CHOICES, ColorButton

        w, lay = page(
            "Overlay",
            "A small box over the game that shows what you said and whether it worked. Clicks "
            "pass straight through it.",
        )
        o = self.cfg["overlay"]
        box, bl = card("Show the Overlay")
        self.ov_enabled = QCheckBox("Turn on the on-screen overlay")
        self.ov_enabled.setChecked(bool(o.get("enabled")))
        bl.addWidget(self.ov_enabled)
        self.ov_listening = QCheckBox("Show it while Void Command is listening")
        self.ov_listening.setChecked(bool(o.get("show_listening", True)))
        bl.addWidget(self.ov_listening)
        bl.addWidget(
            label(
                "Green means the command ran, amber means it didn't catch you, and red means it "
                "couldn't run, for example because the action has no keybind.",
                "muted",
                wrap=True,
            )
        )
        bl.addWidget(
            label(
                "The overlay only shows over Star Citizen in Borderless or Windowed mode.",
                "muted",
                wrap=True,
            )
        )
        lay.addWidget(box)

        box, bl = card(
            "Look and Position",
            "You can also change these on the overlay itself, which is the easiest way to "
            "move and resize it.",
        )
        form = form_layout()
        self.ov_show = QComboBox()
        for key, text in SHOW_CHOICES.items():
            self.ov_show.addItem(text, key)
        self.ov_show.setCurrentIndex(max(0, self.ov_show.findData(o.get("show", "both"))))
        form.addRow("Show", self.ov_show)
        self.ov_size = QSpinBox()
        self.ov_size.setRange(*FONT_RANGE)
        self.ov_size.setSuffix(" pt")
        self.ov_size.setValue(int(o.get("font_size", 15)))
        form.addRow("Text size", self.ov_size)
        self.ov_color = ColorButton(o.get("color", PALETTE["text"]))
        form.addRow("Text colour", self.ov_color)
        self.ov_opacity = QSlider(Qt.Orientation.Horizontal)
        self.ov_opacity.setRange(0, 100)
        self.ov_opacity.setValue(round(float(o.get("opacity", 0.8)) * 100))
        self.ov_opacity.setMaximumWidth(240)
        form.addRow("Background", self.ov_opacity)
        self.ov_linger = QSpinBox()
        self.ov_linger.setRange(1, 30)
        self.ov_linger.setSuffix(" s")
        self.ov_linger.setValue(int(o.get("linger_s", 4)))
        form.addRow("Stays up for", self.ov_linger)
        bl.addLayout(form)
        bl.addWidget(
            label(
                "It appears when you start talking and stays this long after the result.",
                "muted",
                wrap=True,
            )
        )
        clear = QPushButton("Large and Clear")
        clear.setToolTip("Big text, a solid background, and it stays up longer")
        clear.clicked.connect(self._large_and_clear)
        arrange = QPushButton("Arrange Overlay…")
        arrange.setToolTip("Saves your settings, then shows the overlay so you can move it")
        arrange.clicked.connect(self._arrange_overlay)
        bl.addLayout(row(arrange, clear, spacing=8))
        bl.addWidget(
            label(
                "Tip: set an Arrange Overlay key in Settings › Keybinds to move it while "
                "you're in the game.",
                "muted",
                wrap=True,
            )
        )
        lay.addWidget(box)

        box, bl = card(
            "Sequence Messages",
            "A sequence can show a message, like “Reload missiles”, with an icon and a "
            "colour. Pick a step’s overlay in the sequence editor: this one, or a second "
            "overlay of its own.",
        )
        arrange_msg = QPushButton("Arrange Message Overlay…")
        arrange_msg.setToolTip(
            "Saves your settings, then shows the message overlay so you can move it, resize "
            "it and set its text size, background and how long it stays"
        )
        arrange_msg.clicked.connect(self._arrange_message_overlay)
        bl.addLayout(row(arrange_msg))
        lay.addWidget(box)
        lay.addStretch(1)
        return w

    def _arrange_message_overlay(self) -> None:
        self.arrange_message_overlay = True
        self.accept()

    def _large_and_clear(self) -> None:
        from dudecmd.ui.overlay import LARGE_AND_CLEAR as L

        self.ov_size.setValue(L["font_size"])
        self.ov_opacity.setValue(round(L["opacity"] * 100))
        self.ov_linger.setValue(L["linger_s"])
        self.ov_show.setCurrentIndex(max(0, self.ov_show.findData(L["show"])))
        self.ov_enabled.setChecked(True)

    def _arrange_overlay(self) -> None:
        """Arranging happens outside this window, so save and close first."""
        self.ov_enabled.setChecked(True)
        self.arrange_overlay = True
        self.accept()

    # -- General --
    def _general(self) -> QWidget:
        w, lay = page(
            "General",
            "How Void Command starts and closes, where your files live, and updates.",
        )
        ui = self.cfg["ui"]
        box, bl = card("Application")
        self.tray = QCheckBox("Keep Void Command running in the tray when the window is closed")
        self.tray.setChecked(ui.get("minimize_to_tray", True))
        self.startup = QCheckBox(system.START_AT_LOGIN_LABEL)
        self.startup.setChecked(ui.get("start_with_windows", False))
        for cb in (self.tray, self.startup):
            bl.addWidget(cb)
        lay.addWidget(box)

        box, bl = card(
            "Your Files",
            f"Command sets are saved in {user_files_root()}.",
        )
        sets = QPushButton("Open Command Sets")
        sets.setToolTip(str(user_files_root()))
        sets.clicked.connect(lambda: os.startfile(str(sets_dir())))  # noqa: S606
        data = QPushButton("Open Settings Folder")
        data.setToolTip(str(data_root()))
        data.clicked.connect(lambda: os.startfile(str(data_root())))  # noqa: S606
        logs = QPushButton("Open Log Folder")
        logs.clicked.connect(lambda: os.startfile(str(data_root() / "logs")))  # noqa: S606
        bl.addLayout(row(sets, data, logs, spacing=8))
        lay.addWidget(box)
        lay.addWidget(self._updates_card())
        lay.addStretch(1)
        return w

    # -- Preferences --
    def _typical_hold(self) -> int:
        """The hold most of your hold actions get by default: the game's usual minimum
        plus the safety margin (350 ms for most players)."""
        from collections import Counter

        from dudecmd.input.activation import HOLD, TimingSettings, build_plan
        from dudecmd.pipeline import choose_bind

        margin = TimingSettings().hold_margin_ms
        seen: Counter = Counter()
        index = getattr(self.service, "index", None)
        for a in getattr(index, "actions", []) or []:
            bind = choose_bind(a, None)
            if bind is None:
                continue
            try:
                plan = build_plan(bind, index.activation_modes)
            except Exception:  # noqa: BLE001 - an odd bind shouldn't stop Settings opening
                continue
            if plan.family == HOLD and plan.game_hold_ms:
                seen[plan.game_hold_ms] += 1
        usual = seen.most_common(1)[0][0] if seen else 250
        return usual + margin

    def _preferences(self) -> QWidget:
        from dudecmd.store.config import DEFAULTS

        w, lay = page(
            "Preferences",
            "Starting times for commands and sequence steps. Anything you haven't set by hand "
            "follows these.",
        )
        prefs = {**DEFAULTS["preferences"], **self.cfg.get("preferences", {})}

        def spin(value: int, low: int, high: int, step: int) -> QSpinBox:
            sb = QSpinBox()
            sb.setRange(low, high)
            sb.setSingleStep(step)
            sb.setSuffix(" ms")
            sb.setValue(int(value))
            sb.setFixedWidth(240)
            return sb

        def form_row(form: QFormLayout, text: str, field: QWidget) -> None:
            form.addRow(text, field)

        box, bl = card(
            "Holding a Key",
            "How long keys are held for hold actions, like Engines Set to Max (Hold). Star "
            "Citizen needs some holds to last a minimum time, so they never go shorter than "
            "that.",
        )
        self.pref_hold = spin(prefs["hold_ms"], 0, 30_000, 50)
        self.pref_hold.setSpecialValueText(f"Default game time ({self._typical_hold()} ms)")
        form = form_layout()
        form_row(form, "Default hold time", self.pref_hold)
        bl.addLayout(form)
        bl.addWidget(
            label(
                "A few, like Self Destruct, always get the longer hold they need. Actions that "
                "keep working while held, like throttle, hold for one second when this is left "
                "at the default.",
                "muted",
                wrap=True,
            )
        )
        lay.addWidget(box)

        box, bl = card(
            "Sequences",
            "The times a new sequence step starts with. You can still change any step on "
            "its own in the sequence editor.",
        )
        self.pref_wait = spin(prefs["wait_ms"], 0, 60_000, 100)
        self.pref_after_press = spin(prefs["after_press_ms"], 0, 10_000, 50)
        self.pref_after_hold = spin(prefs["after_hold_ms"], 0, 10_000, 50)
        form = form_layout()
        form_row(form, "Default wait time", self.pref_wait)
        form_row(form, "Wait after a key press", self.pref_after_press)
        form_row(form, "Wait after a hold", self.pref_after_hold)
        bl.addLayout(form)
        bl.addWidget(
            label(
                "Default wait time is used for “+ Add Wait” steps. The other two are the "
                "pause after each action, before the next step starts. Smaller wait times "
                "may result in faster execution, but may result in failures under "
                "sub-optimal performance.",
                "muted",
                wrap=True,
            )
        )
        lay.addWidget(box)

        box, bl = card("Key Presses")
        self.focus_only = QCheckBox("Only press keys while Star Citizen is the active window")
        self.focus_only.setChecked(self.cfg["behavior"]["only_when_game_focused"])
        bl.addWidget(self.focus_only)
        if system.focus_check_available():
            note = label(
                "Leave this on so a misheard command never types into another window.",
                "muted",
                wrap=True,
            )
        else:
            note = label(
                "⚠ Your desktop doesn't let apps see which window is in front (Wayland), so "
                "keys are pressed wherever you are. Mute Void Command when you're not playing.",
                "warnText",
                wrap=True,
            )
        bl.addWidget(note)
        if not system.focus_check_available():
            self.focus_only.setEnabled(False)
        self.tap = QSpinBox()
        self.tap.setRange(20, 200)
        self.tap.setSuffix(" ms")
        self.tap.setValue(self.cfg["behavior"]["tap_ms"])
        form = form_layout()
        form.addRow("Tap length", self.tap)
        bl.addLayout(form)
        bl.addWidget(
            label(
                "How long each quick key press lasts. If the game sometimes misses a tap, "
                "raise it a little.",
                "muted",
                wrap=True,
            )
        )
        lay.addWidget(box)
        lay.addWidget(self._together_card())
        lay.addWidget(self._joined_card())
        lay.addWidget(self.access_page.risky_card())
        reset = QPushButton("Reset to Defaults")
        reset.setToolTip(
            "Put the hold, wait and tap times and the active-window setting back to how they "
            "started. Nothing changes until you press OK."
        )
        reset.clicked.connect(self.reset_preferences)
        lay.addLayout(row(reset))
        lay.addStretch(1)
        return w

    def _together_card(self) -> QWidget:
        box, bl = card(
            "Running at the Same Time",
            "Say a command while a Sequence is running, or start two Sequences, and they "
            "run side by side, up to three at once. Turn this off to have each "
            "one wait for the last to finish.",
        )
        self.concurrent = QCheckBox("Run commands and Sequences at the same time")
        self.concurrent.setChecked(bool(self.cfg["behavior"].get("concurrent", True)))
        bl.addWidget(self.concurrent)
        bl.addWidget(
            label(
                "⚠ When two of them need the same key at once, like tapping a key the other "
                "is holding, or pressing a key while the other holds Alt, it may not do what "
                "you meant. Void Command waits up to three seconds for the key to "
                "be free, then presses it anyway. Abort stops all of them.",
                "warnText",
                wrap=True,
            )
        )
        return box

    def _joined_card(self) -> QWidget:
        b = self.cfg["behavior"]
        box, bl = card(
            "Joined Commands",
            "Say two or three commands in one go with a joining word between them, like "
            "“landing gear and lights on”, and Void Command runs each one in turn.",
        )
        self.combine = QCheckBox("Run joined commands")
        self.combine.setChecked(bool(b.get("combine")))
        bl.addWidget(self.combine)
        self.combine_word = QLineEdit(str(b.get("combine_word") or "and"))
        self.combine_word.setPlaceholderText("and")
        self.combine_word.setMaxLength(24)
        self.combine_word.setFixedWidth(240)
        self.combine_word.setEnabled(self.combine.isChecked())
        self.combine.toggled.connect(self.combine_word.setEnabled)
        form = form_layout()
        form.addRow("Joining word", self.combine_word)
        bl.addLayout(form)
        warn = label(
            "⚠ Use with care. What you say is split at the joining word and each part runs "
            "on its own, so a misheard word can fire a command you didn’t mean. If a whole "
            "phrase matches one of your commands better, like “decoys and flares”, that "
            "command runs instead. Commands that wait for “confirm” never run this way.",
            "warnText",
            wrap=True,
        )
        bl.addWidget(warn)
        return box

    def reset_preferences(self) -> None:
        from dudecmd.store.config import DEFAULTS

        d = DEFAULTS["preferences"]
        self.pref_hold.setValue(d["hold_ms"])
        self.pref_wait.setValue(d["wait_ms"])
        self.pref_after_press.setValue(d["after_press_ms"])
        self.pref_after_hold.setValue(d["after_hold_ms"])
        self.tap.setValue(DEFAULTS["behavior"]["tap_ms"])
        if self.focus_only.isEnabled():
            self.focus_only.setChecked(DEFAULTS["behavior"]["only_when_game_focused"])

    def _updates_card(self) -> QWidget:
        from dudecmd import __version__
        from dudecmd.update import client

        box, bl = card(
            "Updates",
            "Void Command can check GitHub for new versions. Nothing downloads until you click "
            "Update, and your commands and settings are kept."
            if system.IN_PLACE_UPDATES
            else "Void Command can check GitHub for new versions. Nothing downloads until you "
            "click Update, which replaces your AppImage with the new one, wherever you keep "
            "it. Your commands and settings are kept.",
        )
        self.check_updates = QCheckBox("Check for updates when Void Command starts")
        self.check_updates.setChecked(self.cfg.get("updates", {}).get("check_on_start", True))
        bl.addWidget(self.check_updates)
        self.show_whats_new = QCheckBox("Show what's new after an update")
        self.show_whats_new.setChecked(self.cfg.get("ui", {}).get("whats_new", True))
        bl.addWidget(self.show_whats_new)
        check = QPushButton("Check Now")
        check.clicked.connect(self._check_now)
        buttons = [check]
        back = client.rollback_version() if client.install_root() else None
        if back:
            undo = QPushButton(f"Roll Back to {back}")
            undo.clicked.connect(self._roll_back)
            buttons.append(undo)
        bl.addLayout(row(label(f"You have version {__version__}"), 12, *buttons, spacing=8))
        self.update_info = note()
        bl.addWidget(self.update_info)
        return box

    def _check_now(self) -> None:
        from dudecmd.update import client

        banner = getattr(self.parent(), "update_banner", None)
        if client.install_root() is None or banner is None:
            self.update_info.setText("Updates only work in the installed app.")
            return
        self.update_info.setText("Checking for updates…")
        banner.check(silent=False, report=self.update_info.setText)

    def _roll_back(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        from dudecmd.update import client

        back = client.rollback_version()
        root = client.install_root()
        if not back or root is None:
            return
        ok = QMessageBox.question(
            self,
            "Roll back",
            f"Go back to version {back}? Void Command will restart, and your commands "
            "and settings stay as they are.",
        )
        if ok != QMessageBox.StandardButton.Yes:
            return
        try:
            client.launch_updater(client.prepare_rollback(root), root)
        except Exception as exc:
            self.update_info.setText(f"Couldn't roll back: {exc}")
            return
        self.reject()
        win = self.parent()
        if win is not None and hasattr(win, "quit_app"):
            win.quit_app()

    def _check_wake(self, *_args) -> None:
        """Warn when the wake phrase is too short or clashes with a command phrase."""
        from dudecmd.matching.normalize import normalize

        commands = [
            normalize(ph, ())
            for phrases in self.service.commands.phrases().values()
            for ph in phrases
        ]
        text = ""
        for typed in parse_wake_phrases(self.wake.text()):
            wake = normalize(typed, ())
            clash = next((c for c in commands if c == wake or c.startswith(wake + " ")), None)
            if clash:
                text = (
                    f"⚠ “{clash}” is a command that starts like “{typed}”. Pick a wake "
                    "phrase nothing else starts with."
                )
                break
            if len(wake) < 5:
                text = (
                    f"⚠ Very short wake phrases like “{typed}” get triggered by accident. Two "
                    "words, or one longer word, work best."
                )
        self.wake_warn.setText(text)
        self.wake_warn.setVisible(bool(text))

    # -- apply --
    def result_config(self) -> dict:
        self.ensure_all()
        c = copy.deepcopy(self.cfg)
        c["channels"] = [self.channels.item(i).text() for i in range(self.channels.count())]
        c["active_channel"] = self.active.currentText() or None
        c["audio"]["input_device"] = self.mic.currentData()
        c["audio"]["output_device"] = self.speaker.currentData()
        c["push_to_talk"]["triggers"] = self.triggers.texts()
        c["push_to_talk"]["open_mic"] = self.open_mic.isChecked()
        c["push_to_talk"]["open_mic_ptt"] = self.om_ptt.isChecked()
        c["push_to_talk"]["open_mic_triggers"] = list(self._om_keys) if self._om_keys else None
        c["push_to_talk"]["open_mic_history"] = (
            self.open_mic.isChecked() and self.open_mic_history.isChecked()
        )
        c["push_to_talk"]["wake_enabled"] = self.wake_on.isChecked()
        c["push_to_talk"]["wake_phrases"] = parse_wake_phrases(self.wake.text())
        c["push_to_talk"]["wake_grace_s"] = float(self.wake_grace.value())
        r = c["recognition"]
        r.pop("use_gpu", None)
        r["tier"] = self.tier.currentData()
        r["sensitivity"] = self.sens.currentData()
        r["fillers"] = [f.strip().lower() for f in self.fillers.text().split(",") if f.strip()]
        f = c["feedback"]
        f["pack"] = self.pack.current() or f["pack"]
        f["volume"] = self.volume.value() / 100
        f["confirmed_on"] = self.confirmed_on.isChecked()
        f["repeat_on"] = self.repeat_on.isChecked()
        f["aborted_on"] = self.aborted_on.isChecked()
        f["unavailable_on"] = self.unavailable_on.isChecked()
        f["repeat_volume"] = (
            None if self.repeat_same.isChecked() else self.repeat_volume.value() / 100
        )
        self.access_page.apply(c)
        c["behavior"]["only_when_game_focused"] = self.focus_only.isChecked()
        c["behavior"]["tap_ms"] = self.tap.value()
        c["behavior"]["combine"] = self.combine.isChecked()
        c["behavior"]["concurrent"] = self.concurrent.isChecked()
        word = " ".join(self.combine_word.text().lower().split())
        c["behavior"]["combine_word"] = word or "and"
        c["preferences"] = {
            "hold_ms": self.pref_hold.value(),
            "wait_ms": self.pref_wait.value(),
            "after_press_ms": self.pref_after_press.value(),
            "after_hold_ms": self.pref_after_hold.value(),
            "prefer_device": c.get("preferences", {}).get("prefer_device", "keyboard"),
        }
        c["behavior"]["abort_hotkeys"] = self.abort_keys.texts()
        c["behavior"]["voice_abort"] = self.voice_abort.isChecked()
        c["behavior"]["abort_phrases"] = parse_wake_phrases(self.abort_phrases.text())
        c["behavior"].pop("abort_hotkey", None)
        c["behavior"]["mute_hotkey"] = self.mute_key.value()
        c["behavior"]["overlay_hotkey"] = self.overlay_key.value()
        o = c["overlay"]
        o["enabled"] = self.ov_enabled.isChecked()
        o["show_listening"] = self.ov_listening.isChecked()
        o["show"] = self.ov_show.currentData()
        o["font_size"] = self.ov_size.value()
        o["color"] = self.ov_color.color
        o["opacity"] = self.ov_opacity.value() / 100
        o["linger_s"] = self.ov_linger.value()
        c.setdefault("updates", {})["check_on_start"] = self.check_updates.isChecked()
        c.setdefault("ui", {})["whats_new"] = self.show_whats_new.isChecked()
        ui = c["ui"]
        ui["minimize_to_tray"] = self.tray.isChecked()
        for gone in ("show_toggle_notice", "backdrops", "open_sections"):  # retired settings
            ui.pop(gone, None)
        if ui.get("start_with_windows") != self.startup.isChecked():
            try:
                system.set_start_at_login(self.startup.isChecked())
                ui["start_with_windows"] = self.startup.isChecked()
            except OSError:
                pass
        return c

    def accept(self) -> None:
        self.ensure_all()
        if self.mode() == VOICE and not parse_wake_phrases(self.wake.text()):
            self.nav.setCurrentRow(self.pages["Dictation"])
            self.wake_warn.setText(
                "⚠ Voice Activated needs a wake phrase. Add one here, or choose another way "
                "to talk."
            )
            self.wake_warn.setVisible(True)
            self.wake.setFocus()
            return
        clash = self._hotkey_clash()
        if clash:
            self.nav.setCurrentRow(self.pages["Keybinds"])
            self.hotkey_warn.setText(clash)
            self.hotkey_warn.setVisible(True)
            return
        self.service.apply_config(self.result_config())
        super().accept()

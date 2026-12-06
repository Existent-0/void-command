"""Settings › Accessibility: talking, voice control, seeing, hearing, reading. Also the
Risky Commands card on the Preferences page (saved with these settings).

Built by the Settings dialog (`build`), written back by `apply` into the new config.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QWidget,
)

from dudecmd import system
from dudecmd.ui import access
from dudecmd.ui.widgets.common import label, row

TALK_MODES = {
    "hold": "Hold the key while you talk",
    "toggle": "Press once to start, press again to stop",
}
AUTO_STOP = {0.0: "Off", 1.0: "After 1 second", 1.5: "After 1.5 seconds", 2.0: "After 2 seconds",
             3.0: "After 3 seconds"}  # fmt: skip
AUTO_MODES = {
    "auto": "Match Windows" if system.IS_WINDOWS else "Match My Desktop",
    "on": "On",
    "off": "Off",
}
TEXT_SIZES = {"normal": "Normal", "large": "Large", "larger": "Larger"}
TOOLTIP_DELAYS = {"quick": "Quick", "normal": "Normal", "slow": "Slow"}
ID_ROLE = 0x0100


def _combo(choices: dict, value) -> QComboBox:
    c = QComboBox()
    for key, text in choices.items():
        c.addItem(text, key)
    i = c.findData(value)
    c.setCurrentIndex(max(0, i))
    return c


def _auto_value(v) -> str:
    if v in (True, "on"):
        return "on"
    if v in (False, "off"):
        return "off"
    return "auto"


class AccessPage:
    """The widgets on the page. `dlg` is the SettingsDialog (for page/card helpers)."""

    def __init__(self, dlg) -> None:
        self.dlg = dlg
        self.restart_now = False

    def build(self) -> QWidget:
        from dudecmd.ui.settings import card, form_layout, page

        d = self.dlg
        a = {**_defaults(), **(d.cfg.get("access") or {})}
        self._start = dict(a)
        w, lay = page(
            "Accessibility",
            "Turn on whatever makes Void Command easier for you to talk to, see, hear and use. "
            "None of it changes how commands reach the game.",
        )

        # -- Speaking --
        box, bl = card("Speaking")
        bl.addWidget(
            label(
                "“Press once to talk” and “Stop listening after silence” are with your "
                "push-to-talk key on the Dictation page.",
                "muted",
                wrap=True,
            )
        )
        self.patient = QCheckBox("Patient listening")
        self.patient.setChecked(bool(a["patient"]))
        self.patient.setToolTip(
            "Waits a little longer for you to finish, keeps listening a moment after you "
            "let go, and accepts a looser match."
        )
        self.stutter = QCheckBox("Ignore repeated words and false starts")
        self.stutter.setChecked(bool(a["stutter"]))
        self.stutter.setToolTip(
            "“Gear, gear down” or “la- landing gear” still count as the phrase."
        )
        bl.addWidget(self.patient)
        bl.addWidget(self.stutter)
        bl.addWidget(
            label(
                "Patient listening helps if you speak slowly or pause mid-phrase, but it makes a"
                " wrong command a bit more likely, so consider turning on Risky Commands in "
                "Preferences.",
                "muted",
                wrap=True,
            )
        )
        lay.addWidget(box)

        # -- Voice control --
        box, bl = card(
            "Voice Control",
            "Switch pages, open Settings or bring the window to the front by voice.",
        )
        self.voice_control = QCheckBox("Control Void Command by voice")
        self.voice_control.setChecked(bool(a["voice_control"]))
        bl.addWidget(self.voice_control)
        bl.addWidget(
            label(
                "“repeat that” or “do that again” · “mute voice commands” · “open commands”, "
                "“open sequences”, “open diagnostics”, “open settings” · “show void command”",
                "muted",
                wrap=True,
            )
        )
        bl.addWidget(
            label(
                "Commands set to keep holding let go when you say “release” or “let go”, with or"
                " without this switch.",
                "muted",
                wrap=True,
            )
        )
        lay.addWidget(box)

        # -- Seeing --
        box, bl = card("Seeing")
        form = form_layout()
        self.scale = QComboBox()
        for s in access.SCALES:
            self.scale.addItem(f"{s}%", s)
        self.scale.setCurrentIndex(max(0, self.scale.findData(int(a["scale"]))))
        form.addRow("Interface scale", self.scale)
        self.text_size = _combo(TEXT_SIZES, a["text_size"])
        form.addRow("Text size", self.text_size)
        self.high_contrast = _combo(AUTO_MODES, _auto_value(a["high_contrast"]))
        self.high_contrast.setToolTip("Black and white with bright, clear colours.")
        form.addRow("High contrast", self.high_contrast)
        self.reduce_motion = _combo(AUTO_MODES, _auto_value(a["reduce_motion"]))
        self.reduce_motion.setToolTip("No spinning splash, no pulsing or fading overlay.")
        form.addRow("Reduce motion", self.reduce_motion)
        bl.addLayout(form)
        if not system.IS_WINDOWS:
            bl.addWidget(
                label(
                    "⚠ On Linux, Match My Desktop only reads GNOME's settings. On other "
                    "desktops it may not follow yours; pick On or Off instead.",
                    "warnText",
                    wrap=True,
                )
            )
        self.big_targets = QCheckBox("Bigger buttons and tick boxes")
        self.big_targets.setChecked(bool(a["big_targets"]))
        self.focus_outline = QCheckBox("Bold outline on whatever has keyboard focus")
        self.focus_outline.setChecked(bool(a["focus_outline"]))
        self.symbols = QCheckBox("Show symbols with colours (✓ ⚠ ✕)")
        self.symbols.setChecked(bool(a["status_symbols"]))
        self.symbols.setToolTip(
            "Adds a symbol wherever colour shows a result, so you don't need to tell "
            "green from red."
        )
        for cb in (self.big_targets, self.focus_outline, self.symbols):
            bl.addWidget(cb)
        self.restart_note = label("", "muted", wrap=True)
        self.restart_btn = QPushButton("Restart Now")
        self.restart_btn.setToolTip("Saves your settings and restarts Void Command")
        self.restart_btn.clicked.connect(self._restart)
        bl.addLayout(row(self.restart_note, self.restart_btn, spacing=8))
        self.scale.currentIndexChanged.connect(self._scale_changed)
        self._scale_changed()
        lay.addWidget(box)

        # -- Hearing --
        box, bl = card("Hearing")
        self.visual_only = QCheckBox("Visual only: no sounds, show everything on screen")
        self.visual_only.setChecked(bool(a["visual_only"]))
        self.visual_only.setToolTip(
            "Mutes the voice and turns the overlay and captions on, so every reply is "
            "something you can see."
        )
        self.captions = QCheckBox("Captions: write out what the voice says on the overlay")
        self.captions.setChecked(bool(a["captions"]))
        bl.addWidget(self.visual_only)
        bl.addWidget(self.captions)
        bl.addWidget(
            label(
                "You can also give “didn't catch that” its own volume in Vocal Feedback.",
                "muted",
                wrap=True,
            )
        )
        lay.addWidget(box)

        # -- Reading and navigating --
        box, bl = card("Reading and Getting Around")
        self.simple = QCheckBox("Simple mode: hide timing and advanced options")
        self.simple.setChecked(bool(a["simple_mode"]))
        self.simple.setToolTip(
            "Hides the mapping picker, key choice and hold and wait times. Everything keeps "
            "working with your defaults."
        )
        bl.addWidget(self.simple)
        form = form_layout()
        self.tip_delay = _combo(TOOLTIP_DELAYS, a["tooltip_delay"])
        form.addRow("Tooltips appear", self.tip_delay)
        bl.addLayout(form)
        self.tips_stay = QCheckBox("Keep tooltips open until the mouse moves away")
        self.tips_stay.setChecked(bool(a["tooltips_stay"]))
        bl.addWidget(self.tips_stay)
        bl.addWidget(
            label(
                "Keyboard: Ctrl+1, 2 and 3 open Commands, Sequences and Diagnostics, Ctrl+4 "
                "opens Settings, and Ctrl+K searches everything. Alt+Up and Alt+Down move a "
                "sequence step, and Alt+Left and Alt+Right move a filter chip. Screen readers "
                "like Narrator and NVDA can read every button.",
                "muted",
                wrap=True,
            )
        )
        lay.addWidget(box)
        lay.addStretch(1)
        return w

    # -- helpers --
    def talk_form(self):
        """Settings › Dictation › Push-to-Talk: hold or press once, and stop after
        silence. Saved with the accessibility settings ("access"), where they started."""
        from dudecmd.ui.settings import form_layout

        a = {**_defaults(), **(self.dlg.cfg.get("access") or {})}
        form = form_layout()
        self.talk_mode = _combo(TALK_MODES, a["talk_mode"])
        self.talk_mode.setToolTip(
            "Press once to start talking and again when you're done, instead of holding "
            "the key the whole time."
        )
        form.addRow("How to talk", self.talk_mode)
        self.auto_stop = _combo(AUTO_STOP, float(a["auto_stop_s"] or 0.0))
        self.auto_stop.setToolTip(
            "Stops listening on its own once you've gone quiet, so you don't have to let "
            "go or press again."
        )
        form.addRow("Stop listening", self.auto_stop)
        return form

    def risky_card(self) -> QWidget:
        """Settings › Preferences › Risky Commands. Saved with the accessibility settings
        ("access"), because it started out there."""
        from dudecmd.ui.settings import card

        a = {**_defaults(), **(self.dlg.cfg.get("access") or {})}
        box, bl = card(
            "Risky Commands",
            "These wait for you to say “confirm” before they run, so a misheard command "
            "can't set them off.",
        )
        self.confirm = QCheckBox("Confirm risky commands")
        self.confirm.setChecked(bool(a["confirm_risky"]))
        self.confirm.setToolTip(
            "These wait for you to say “confirm” within 10 seconds. Anything else cancels."
        )
        bl.addWidget(self.confirm)
        self.confirm_list = QListWidget()
        self.confirm_list.setObjectName("keyList")
        self.confirm_list.setMaximumHeight(120)
        for aid in a["confirm_actions"]:
            self._add_confirm(aid)
        bl.addWidget(self.confirm_list)
        add = QPushButton("Add…")
        add.clicked.connect(self._pick_confirm)
        rm = QPushButton("Remove")
        rm.clicked.connect(
            lambda: [
                self.confirm_list.takeItem(self.confirm_list.row(it))
                for it in self.confirm_list.selectedItems()
            ]
        )
        bl.addLayout(row(add, rm, spacing=8))
        return box

    def _add_confirm(self, aid: str) -> None:
        for i in range(self.confirm_list.count()):
            if self.confirm_list.item(i).data(ID_ROLE) == aid:
                return
        action = self.dlg.service.action(aid)
        it = QListWidgetItem(action.label if action else aid)
        it.setData(ID_ROLE, aid)
        it.setToolTip(aid)
        self.confirm_list.addItem(it)

    def _pick_confirm(self) -> None:
        from dudecmd.ui.commands_tab import ActionPicker

        dlg = ActionPicker(
            self.dlg.service,
            self.dlg,
            title="Commands to Confirm",
            subtitle="Pick actions that should wait for you to say “confirm” before they run.",
            mark_added=False,
        )
        if dlg.exec() == ActionPicker.DialogCode.Accepted:
            for aid in dlg.chosen():
                self._add_confirm(aid)
            self.confirm.setChecked(True)

    def _scale_changed(self, *_args) -> None:
        changed = self.scale.currentData() != int(self._start["scale"])
        self.restart_note.setText(
            "Interface scale takes effect after a restart." if changed else ""
        )
        self.restart_btn.setVisible(changed)
        self.restart_note.setVisible(changed)

    def _restart(self) -> None:
        self.restart_now = True
        self.dlg.accept()

    def apply(self, c: dict) -> None:
        a = c.setdefault("access", {})
        a.update(
            {
                "talk_mode": self.talk_mode.currentData(),
                "auto_stop_s": float(self.auto_stop.currentData()),
                "patient": self.patient.isChecked(),
                "stutter": self.stutter.isChecked(),
                "voice_control": self.voice_control.isChecked(),
                "confirm_risky": self.confirm.isChecked(),
                "confirm_actions": [
                    self.confirm_list.item(i).data(ID_ROLE)
                    for i in range(self.confirm_list.count())
                ],
                "scale": int(self.scale.currentData()),
                "text_size": self.text_size.currentData(),
                "high_contrast": self.high_contrast.currentData(),
                "big_targets": self.big_targets.isChecked(),
                "focus_outline": self.focus_outline.isChecked(),
                "status_symbols": self.symbols.isChecked(),
                "reduce_motion": self.reduce_motion.currentData(),
                "visual_only": self.visual_only.isChecked(),
                "captions": self.captions.isChecked(),
                "simple_mode": self.simple.isChecked(),
                "tooltip_delay": self.tip_delay.currentData(),
                "tooltips_stay": self.tips_stay.isChecked(),
            }
        )


def _defaults() -> dict:
    from dudecmd.store.config import DEFAULTS

    return dict(DEFAULTS.get("access", {}))

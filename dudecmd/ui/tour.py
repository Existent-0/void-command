"""A short guided tour of the main window and the Settings pages that matter most.

The window is dimmed except for one part at a time, with a card beside it saying what it
is for. Back, Next and Skip move through it; Esc closes it. It runs once on first start
and any time from Take the Tour in the logo menu. For the Settings stops it opens the Settings
window itself and moves onto it, then closes it again (nothing is changed).
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from dudecmd.ui.widgets.common import PALETTE, label

CARD_W = 340
EDGE = 8  # the lit box stays this far inside the window, clear of its edge
# ...but only this far from the top: the top bar sits under the title bar, and the logo
# fills it, so a deeper margin would cut into the logo.
TOP_EDGE = 3
GAP = 14  # between the lit box and the card


@dataclass(frozen=True)
class Stop:
    title: str
    text: str
    # What to light up: attribute paths on the main window, all lit as one box. None or
    # () shows the card in the middle.
    target: tuple[str, ...] | None
    page: str | None = None  # "commands" | "sequences" | "diagnostics"
    settings: str | None = None  # a Settings page name: the stop opens Settings there
    turn_on: bool = False  # offers Turn On, which switches the page's feature on for you
    pad: int = 4  # room around what it lights up; less hugs a button with its own margin


STOPS = (
    Stop(
        "Welcome to Void Command",
        "Hold your push-to-talk key, say a phrase, and Void Command presses the matching "
        "Star Citizen keybind for you. This tour shows you around in about a minute.",
        None,
        "commands",
    ),
    Stop(
        "Categories",
        "Every action from your keybinds in groups. Categorized View sorts them by "
        "what they're for; In-Game View matches the game's keybind menu. The numbers show "
        "how many in each group already have commands.",
        ("commands_tab.cat_dock",),
        "commands",
    ),
    Stop(
        "Search and Mapping",
        "Find any action or command by typing. The drop-down picks what's listed: only "
        "the actions you've given commands, everything you have a keybind for, or every "
        "action in the game. Your commands are kept whichever you pick.",
        ("commands_tab.search", "commands_tab.add_btn"),
        "commands",
    ),
    Stop(
        "Your Actions",
        "Pick an action to give it commands. Ready ones work by voice straight away. "
        "Unbound and Needs Key ones start working once they have a keyboard bind, and Void "
        "Command can suggest one that's free. The filters narrow the list, and you can "
        "drag them into your own order.",
        ("commands_tab.actions",),
        "commands",
    ),
    Stop(
        "Command Editor",
        "Type the phrases you want to say for the selected action. Two or three words work "
        "best. Hold to Test checks a phrase is understood without pressing anything in "
        "the game.",
        ("commands_tab.dock",),
        "commands",
    ),
    Stop(
        "Sequences",
        "One phrase, several actions in a row: “combat ready” could raise shields, power "
        "weapons, and arm missiles. Record one from your keyboard, or share them with "
        "friends using Import and Export.",
        ("nav_buttons.Sequences",),
        "sequences",
    ),
    Stop(
        "Diagnostics",
        "Practice your phrases and see what was heard and how fast it reached the game. "
        "When a phrase keeps missing, the Phrase Coach suggests a fix. Test Mode keeps keys "
        "away from the game while you try things.",
        ("nav_buttons.Diagnostics",),
        "diagnostics",
    ),
    Stop(
        "Status",
        "What Void Command is doing right now, and the last thing it heard. Glance here when "
        "a command didn't do what you expected.",
        ("live",),
        "commands",
    ),
    Stop(
        "Refresh, Mute, and Settings",
        "Refresh Binds reads your Star Citizen keybinds again (it usually notices on its "
        "own). Mute switches voice commands off until you press it again. Settings has "
        "everything else.",
        ("reload_btn", "settings_btn"),
        "commands",
    ),
    Stop(
        "Voice",
        "How you talk to it. Push-to-Talk listens while you hold a key (Caps Lock to start "
        "with), Open Mic listens all the time, and Voice Activated waits for a wake phrase.",
        None,
        settings="Voice",
    ),
    Stop(
        "Sound",
        "Your microphone and speakers, and the voice that answers you: how loud it is and "
        "when it speaks.",
        None,
        settings="Sound",
    ),
    Stop(
        "Overlays",
        "Boxes over the game: what was heard, notes you can type in, and the Contract "
        "Board, which lists your hauling contracts by stop. Turn them on and place them here.",
        None,
        settings="Overlays",
    ),
    Stop(
        "Optical Character Recognition",
        "Lets Void Command read the game window. Turn it on to name mining scans "
        "and to let Sequences click buttons by their text, even when they move. Turn On "
        "switches both on for you.",
        None,
        settings="Optical Character Recognition",
        turn_on=True,
    ),
    Stop(
        "Macro Pad",
        "Got an Elgato Stream Deck or a VSD Stream Dock? Install the plug-in here to put "
        "your keybinds, Sequences and the Contract Board on its buttons.",
        None,
        settings="Macro Pad",
    ),
    Stop(
        "Accessibility",
        "Bigger text, high contrast, captions, and more patient listening if talking is "
        "hard. You can even run the app by voice.",
        None,
        settings="Accessibility",
    ),
    Stop(
        "The Menu",
        "Click the logo to open, save, and share command sets. Quick Search (Ctrl+K) jumps to "
        "anything, and the User Guide (F1) explains every feature. That's the tour. "
        "Enjoy the flight!",
        ("file_btn",),
        pad=-1,  # the logo button has room around the tile already
    ),
)


def _resolve(window, path: str) -> QWidget | None:
    obj = window
    for part in path.split("."):
        if isinstance(obj, dict):
            obj = obj.get(part)
        else:
            obj = getattr(obj, part, None)
        if obj is None:
            return None
    return obj if isinstance(obj, QWidget) else None


class Tour(QWidget):
    def __init__(self, window) -> None:
        super().__init__(window)
        self.window_ = window
        self.index = 0
        self.hole = QRect()
        self.holes: list[QRect] = []
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.card = QFrame(self)
        self.card.setObjectName("tourCard")
        self.card.setFixedWidth(CARD_W)
        lay = QVBoxLayout(self.card)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(10)
        self.count = label("", "statCaption")
        self.title = label("", "cardTitle", wrap=True)
        self.text = label("", wrap=True)
        lay.addWidget(self.count)
        lay.addWidget(self.title)
        lay.addWidget(self.text)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.skip = QPushButton("Skip Tour")
        self.skip.setObjectName("link")
        self.skip.clicked.connect(self.finish)
        self.back = QPushButton("Back")
        self.back.clicked.connect(lambda: self.go(self.index - 1))
        self.next = QPushButton("Next")
        self.next.setObjectName("primary")
        self.next.clicked.connect(lambda: self.go(self.index + 1))
        buttons.addWidget(self.skip)
        buttons.addStretch(1)
        buttons.addWidget(self.back)
        buttons.addWidget(self.next)
        self.turn_on = QPushButton("Turn On")
        self.turn_on.setToolTip("Turns on Optical Character Recognition and mining scans")
        self.turn_on.clicked.connect(self._turn_on)
        buttons.addWidget(self.turn_on)
        lay.addLayout(buttons)
        self.host = window  # the window the tour is drawn over: main window or Settings
        self.dialog = None  # the Settings window, while a Settings stop is showing
        window.installEventFilter(self)

    def start(self) -> None:
        self.setGeometry(self.host.rect())
        self.show()
        self.raise_()
        self.setFocus()
        self.go(0)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt override
        if obj is self.host and event.type() == QEvent.Type.Resize:
            self.setGeometry(self.host.rect())
            self._place()
        return False

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt override
        if event.key() == Qt.Key.Key_Escape:
            self.finish()
        elif event.key() in (Qt.Key.Key_Right, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.go(self.index + 1)
        elif event.key() == Qt.Key.Key_Left:
            self.go(self.index - 1)

    def go(self, i: int) -> None:
        if i >= len(STOPS):
            self.finish()
            return
        self.index = max(0, i)
        stop = STOPS[self.index]
        self._settings(stop.settings)
        pages = {
            "commands": self.window_.commands_tab,
            "sequences": self.window_.sequences_tab,
            "diagnostics": self.window_.test_tab,
        }
        if stop.page:
            self.window_.tabs.setCurrentWidget(pages[stop.page])
            if stop.page == "commands" and stop.target:
                self.window_.commands_tab.dock.set_shown(True)
                self.window_.commands_tab.cat_dock.set_shown(True)
        self.count.setText(f"Step {self.index + 1} of {len(STOPS)}")
        self.title.setText(stop.title)
        self.text.setText(stop.text)
        self.back.setVisible(self.index > 0)
        self.next.setText("Finish" if self.index == len(STOPS) - 1 else "Next")
        self._show_turn_on(stop)
        self._place()

    def _show_turn_on(self, stop: Stop) -> None:
        from dudecmd import system

        offered = stop.turn_on and system.screen_capture_available()
        self.turn_on.setVisible(offered)
        if not offered:
            self._primary(self.next)
            return
        s = self.window_.service.config.get("screen", {})
        done = bool(s.get("enabled") and s.get("scan"))
        self.turn_on.setText("Turned On" if done else "Turn On")
        self.turn_on.setEnabled(not done)
        self._primary(self.next if done else self.turn_on)

    def _primary(self, button: QPushButton) -> None:
        """One button stands out: Turn On while it's offered, otherwise Next."""
        for b in (self.next, self.turn_on):
            name = "primary" if b is button else ""
            if b.objectName() != name:
                b.setObjectName(name)
                b.style().unpolish(b)
                b.style().polish(b)

    def _turn_on(self) -> None:
        """Optical Character Recognition and mining scans on, saved straight away (the
        tour closes Settings without saving what's on its pages)."""
        from dudecmd.store.config import save_config

        service = self.window_.service
        service.config.setdefault("screen", {}).update(enabled=True, scan=True)
        save_config(service.config)
        service.apply_screen()
        if self.dialog is not None:  # the page shows it, too
            for name in ("scr_enabled", "scr_scan"):
                switch = getattr(self.dialog, name, None)
                if switch is not None:
                    switch.setChecked(True)
        reload = getattr(self.window_, "_reload_pages", None)
        if reload is not None:
            reload()  # Sequences' text steps stop saying they need it
        self._show_turn_on(STOPS[self.index])
        self.setFocus()

    def _move_to(self, host: QWidget) -> None:
        if host is self.host:
            return
        self.host.removeEventFilter(self)
        self.host = host
        self.setParent(host)
        host.installEventFilter(self)
        self.setGeometry(host.rect())
        self.show()
        self.raise_()
        self.setFocus()

    def _settings(self, page: str | None) -> None:
        """Open Settings at `page`, or close it again when the stop isn't in Settings."""
        if page is None:
            if self.dialog is not None:
                self._move_to(self.window_)
                dlg, self.dialog = self.dialog, None
                dlg.finished.disconnect(self._dialog_closed)
                dlg.reject()  # look only: nothing in it was changed
                dlg.deleteLater()
            return
        if self.dialog is None:
            from dudecmd.ui.settings import SettingsDialog

            self.dialog = SettingsDialog(self.window_.service, self.window_, page)
            self.dialog.finished.connect(self._dialog_closed)
            self.dialog.show()
        self.dialog.nav.setCurrentRow(self.dialog.pages[page])
        self._move_to(self.dialog)

    def _dialog_closed(self, *_args) -> None:
        # Closed from its own title bar during the tour: end the tour too.
        if self.dialog is not None:
            self.dialog.deleteLater()
        self.dialog = None
        self._move_to(self.window_)
        self.finish()

    def _settings_holes(self) -> tuple[QRect, QRect]:
        dlg = self.dialog
        item = dlg.nav.item(dlg.nav.currentRow())
        r = dlg.nav.visualItemRect(item)
        tab = QRect(dlg.nav.viewport().mapTo(dlg, r.topLeft()), r.size())
        page = QRect(dlg.stack.mapTo(dlg, QPoint(0, 0)), dlg.stack.size())
        return tab.adjusted(-2, -2, 2, 2), page.adjusted(-2, -2, 2, 2)

    def _target_rect(self, stop: Stop) -> QRect:
        """The box around everything the stop lights up, kept inside the window so its
        edge always shows."""
        box = QRect()
        for path in stop.target or ():
            w = _resolve(self.window_, path)
            if w is not None and w.isVisible():
                box = box.united(QRect(w.mapTo(self.window_, QPoint(0, 0)), w.size()))
        if box.isNull():
            return box
        inside = self.rect().adjusted(EDGE, TOP_EDGE, -EDGE, -EDGE)
        return box.adjusted(-stop.pad, -stop.pad, stop.pad, stop.pad).intersected(inside)

    def _place(self) -> None:
        stop = STOPS[self.index]
        self.holes: list[QRect] = []
        self.hole = QRect()
        if stop.settings and self.dialog is not None:
            inside = self.rect().adjusted(EDGE, EDGE, -EDGE, -EDGE)
            self.holes = [h.intersected(inside) for h in self._settings_holes()]
        else:
            self.hole = self._target_rect(stop)
        # Wrapped labels need their height worked out for the card's fixed width;
        # adjustSize() alone sizes them for one line and the text gets cut off.
        lay = self.card.layout()
        lay.activate()
        ch = max(lay.totalHeightForWidth(CARD_W), lay.totalMinimumSize().height())
        self.card.setFixedHeight(ch)
        cw = CARD_W
        W, H = self.width(), self.height()

        def fit(x: int, y: int) -> QRect:
            return QRect(max(12, min(W - cw - 12, x)), max(12, min(H - ch - 12, y)), cw, ch)

        if self.holes:  # Settings: bottom left, over the empty end of the page list
            spot = fit(12, H - ch - 12)
        elif self.hole.isNull():
            spot = fit((W - cw) // 2, (H - ch) // 2)
        else:
            # Below the box, beside it or above it: the first spot that doesn't cover it.
            h, gap = self.hole, GAP
            tries = [
                fit(h.center().x() - cw // 2, h.bottom() + gap),
                fit(h.right() + gap, h.top()),
                fit(h.left() - gap - cw, h.top()),
                fit(h.center().x() - cw // 2, h.top() - gap - ch),
            ]
            spot = next((r for r in tries if not r.intersects(h)), None)
            if spot is None:  # nearly the whole window: sit inside it, bottom right
                spot = fit(h.right() - cw - 24, h.bottom() - ch - 24)
        self.card.move(spot.topLeft())
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        shade = QPainterPath()
        shade.addRect(QRectF(self.rect()))
        holes = [h for h in [self.hole, *self.holes] if not h.isNull()]
        for h in holes:
            hole = QPainterPath()
            hole.addRoundedRect(QRectF(h), 8, 8)
            shade = shade.subtracted(hole)
        p.fillPath(shade, QColor(5, 4, 9, 175))
        p.setPen(QPen(QColor(PALETTE["accent_light"]), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for h in holes:
            p.drawRoundedRect(QRectF(h), 8, 8)
        p.end()

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt override
        event.accept()  # the window underneath stays still during the tour

    def finish(self) -> None:
        cfg = getattr(self.window_.service, "config", None)
        if cfg is not None:
            cfg["ui"]["toured"] = True
        if self.dialog is not None:
            self._settings(None)
        self.host.removeEventFilter(self)
        self.hide()
        self.deleteLater()

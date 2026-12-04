"""A short guided tour of the main window and the Settings pages that matter most.

The window is dimmed except for one part at a time, with a card beside it saying what it
is for. Back, Next and Skip move through it; Esc closes it. It runs once on first start
and any time from File › Take the Tour. For the Settings stops it opens the Settings
window itself and moves onto it, then closes it again (nothing is changed).
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from dudecmd.ui.widgets.common import PALETTE, label

CARD_W = 400
PAD = 6


@dataclass(frozen=True)
class Stop:
    title: str
    text: str
    target: str | None  # attribute path on the main window, or None for the centre
    page: str | None = None  # "commands" | "sequences" | "diagnostics"
    settings: str | None = None  # a Settings page name: the stop opens Settings there


STOPS = (
    Stop(
        "Welcome to Void Command",
        "Void Command lets you fly with your voice. Hold your push-to-talk key, say a "
        "phrase, and it presses the matching Star Citizen keybind for you. This quick tour "
        "shows you around. It only takes a minute.",
        None,
    ),
    Stop(
        "Commands",
        "Every action from your Star Citizen keybinds lives here. Give an action a phrase "
        "and it becomes a voice command.",
        "nav_buttons.Commands",
        "commands",
    ),
    Stop(
        "Categories",
        "Categorized View groups actions by what they're for, in alphabetical order. "
        "In-Game View lists them the same way as the in-game keybind menu. The numbers "
        "show how many actions in each category already have phrases.",
        "commands_tab.categories",
        "commands",
    ),
    Stop(
        "Search and Filters",
        "Type to find an action or a phrase you've already saved. The filters below narrow "
        "the list, and you can drag them into whatever order suits you.",
        "commands_tab.search",
        "commands",
    ),
    Stop(
        "The Action List",
        "Pick any action to edit it. Status tells you whether it's bound in the game: "
        "Ready actions work by voice straight away. Unbound and Needs Key ones start "
        "working as soon as you give them a keyboard bind in Star Citizen.",
        "commands_tab.actions",
        "commands",
    ),
    Stop(
        "Command Editor",
        "Add phrases for the selected action here. Short phrases of two or three words work "
        "best. Hold to Test lets you say a phrase and check it's understood without sending "
        "anything to the game. The arrow at the top tucks the editor away when you need room.",
        "commands_tab.dock",
        "commands",
    ),
    Stop(
        "Mapping Mode",
        "Choose how much of the game you see: only the commands you've added, everything "
        "you have a keybind for, or every action in the game. Your phrases are kept "
        "whichever you pick.",
        "commands_tab.mode_pick",
        "commands",
    ),
    Stop(
        "Sequences",
        "A sequence presses several actions in a row from one phrase, like “attack mode” "
        "setting weapons, engines and shields to maximum. You can share sequences with "
        "friends using Import and Export.",
        "nav_buttons.Sequences",
        "sequences",
    ),
    Stop(
        "Diagnostics",
        "Practise your phrases here and see exactly what was heard and how quickly it "
        "reached the game. The Phrase Coach suggests fixes when something keeps missing, "
        "and Test Mode keeps keys from reaching the game while you experiment.",
        "nav_buttons.Diagnostics",
        "diagnostics",
    ),
    Stop(
        "Refresh Binds",
        "Changed your keybinds in Star Citizen? Void Command usually notices on its own, but "
        "this reads them again straight away.",
        "reload_btn",
    ),
    Stop(
        "Mute",
        "Switches voice commands off until you press it again, handy for when you're "
        "chatting with friends. You can also give it a hotkey in Settings.",
        "mute_btn",
    ),
    Stop(
        "Settings",
        "Your keys, microphone, voice and overlay all live in Settings. Here are the pages "
        "you'll use most.",
        "settings_btn",
    ),
    Stop(
        "Listening",
        "Set your push-to-talk key here (Caps Lock to start with), choose to hold it or "
        "press once, or turn on Open Mic to talk without one. Keyboard keys, mouse "
        "buttons and joystick buttons all work. "
        "Hotkeys for Mute, Abort Sequence and the overlay are on the Keybinds page.",
        None,
        settings="Listening",
    ),
    Stop(
        "Speech Recognition",
        "Light and Loose suit most people: fast, and easygoing about how you say things. "
        "If commands get mixed up, try Standard or Strict. The speed test shows how quickly "
        "your PC keeps up.",
        None,
        settings="Speech Recognition",
    ),
    Stop(
        "Vocal Feedback",
        "Pick the voice that answers you, how loud it is and when it speaks. You can also "
        "make your own voice from recordings and give single commands a different voice in "
        "the Command Editor.",
        None,
        settings="Vocal Feedback",
    ),
    Stop(
        "Overlay",
        "An optional on-screen box that shows when you're talking and what was heard, right "
        "over the game. Turn it on here, then drag and resize it with its hotkey.",
        None,
        settings="Overlay",
    ),
    Stop(
        "Accessibility",
        "Help for when talking, reading small text or hearing the voice is hard. Turn on "
        "patient listening, work the app by voice, or use bigger text, high contrast and "
        "captions.",
        None,
        settings="Accessibility",
    ),
    Stop(
        "File Menu",
        "Open, save and share command sets here. Quick Search (Ctrl+K) jumps to anything in "
        "the app, and the User Guide (F1) explains every feature in more detail. That's the "
        "tour. Enjoy the flight!",
        "file_btn",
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
            if stop.page == "commands":
                self.window_.commands_tab.dock.set_shown(True)
                self.window_.commands_tab.cat_dock.set_shown(True)
        self.count.setText(f"{self.index + 1} of {len(STOPS)}")
        self.title.setText(stop.title)
        self.text.setText(stop.text)
        self.back.setVisible(self.index > 0)
        self.next.setText("Finish" if self.index == len(STOPS) - 1 else "Next")
        self._place()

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

    def _place(self) -> None:
        stop = STOPS[self.index]
        self.holes: list[QRect] = []
        if stop.settings and self.dialog is not None:
            self.holes = list(self._settings_holes())
            self.hole = QRect()
        else:
            target = _resolve(self.window_, stop.target) if stop.target else None
            if target is not None and target.isVisible():
                top_left = target.mapTo(self.window_, QPoint(0, 0))
                self.hole = QRect(top_left, target.size()).adjusted(-PAD, -PAD, PAD, PAD)
            else:
                self.hole = QRect()
        # Wrapped labels need their height worked out for the card's fixed width;
        # adjustSize() alone sizes them for one line and the text gets cut off.
        lay = self.card.layout()
        lay.activate()
        ch = max(lay.totalHeightForWidth(CARD_W), lay.totalMinimumSize().height())
        self.card.setFixedHeight(ch)
        cw = CARD_W
        W, H = self.width(), self.height()
        if self.holes:  # Settings: bottom left, over the empty end of the page list
            x, y = 12, H - ch - 12
        elif self.hole.isNull():
            x, y = (W - cw) // 2, (H - ch) // 2
        else:
            # Below the target if there's room, otherwise beside it, otherwise above.
            gap = 14
            if self.hole.bottom() + gap + ch < H:
                x, y = self.hole.center().x() - cw // 2, self.hole.bottom() + gap
            elif self.hole.right() + gap + cw < W:
                x, y = self.hole.right() + gap, self.hole.center().y() - ch // 2
            elif self.hole.left() - gap - cw > 0:
                x, y = self.hole.left() - gap - cw, self.hole.center().y() - ch // 2
            else:
                x, y = self.hole.center().x() - cw // 2, self.hole.top() - gap - ch
        x = max(12, min(W - cw - 12, x))
        y = max(12, min(H - ch - 12, y))
        self.card.move(x, y)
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

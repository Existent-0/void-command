"""A note over the game (spec Epic E): rich text the player edits, then pins or hides.

Two states (spec 3.3):
* editing: takes the mouse and keyboard, shows the toolbar and a 1 px accent edge.
  Opened by the player only (Overlay Focus, a phrase, the tray, Settings). Esc, the
  key again, or 20 s with no mouse or typing closes it, and focus goes back to the window
  that was in front (the game).
* closed: click-through, never focused, read-only. Shown only while pinned.

Formatting is Qt's own rich text. Each change saves a second later.
"""

from __future__ import annotations

import re

from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QIcon,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QShortcut,
    QTextBlockFormat,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QTextListFormat,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from dudecmd.store.notes import Note, save_note
from dudecmd.ui.widgets.common import PALETTE

IDLE_S = 20  # editing closes after this long with no mouse or typing
SAVE_MS = 1000  # changes save this long after the last one
GRIP = 7  # px around the edge that resize the note while editing
MIN_W, MIN_H = 340, 120  # room for the toolbar, and a line or two of text
SIZES = (("Small", 9), ("Normal", 11), ("Large", 14), ("Huge", 18))
OWN_FONTS = ("Lato", "Saira Semi Condensed")  # Void Command's own
# Fonts the system already has, listed only when installed. Never bundled for notes.
SYSTEM_FONTS = ("Segoe UI", "Consolas", "Georgia", "Cascadia Mono", "Sans Serif", "Serif",
                "Monospace", "DejaVu Sans", "DejaVu Serif", "DejaVu Sans Mono")  # fmt: skip


def note_fonts() -> list[str]:
    from PySide6.QtGui import QFontDatabase

    have = set(QFontDatabase.families())
    return [*OWN_FONTS, *(f for f in SYSTEM_FONTS if f in have)]  # ours ship with the app


RADIUS = 10
CHECKED = QTextBlockFormat.MarkerType.Checked
UNCHECKED = QTextBlockFormat.MarkerType.Unchecked
NO_MARKER = QTextBlockFormat.MarkerType.NoMarker
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
# Plain text that is really Markdown: a list, a check box, or a heading at a line start.
_MARKDOWN_LINE = re.compile(r"^\s*(?:[-*+] (?:\[[ xX]\] )?|\d+[.)] |#{1,6} )\S", re.MULTILINE)
_HTML_IMAGE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)


def clean_markdown(md: str) -> str:
    """Markdown with its pictures taken out (notes hold text only)."""
    return _HTML_IMAGE.sub("", _IMAGE.sub("", md))


def plain_text(md: str) -> str:
    """A note as plain text: list marks and check boxes kept, emphasis and # dropped."""
    out = []
    for line in md.splitlines():
        line = re.sub(r"^#{1,6}\s+", "", line)
        line = re.sub(r"(\*\*|__)(.+?)\1", r"\2", line)
        line = re.sub(r"(?<![\w*])[*_](?!\s)(.+?)(?<!\s)[*_](?![\w*])", r"\1", line)
        out.append(line)
    return "\n".join(out).strip() + "\n"


def pin_icon(filled: bool, color: str) -> QIcon:
    """The pin shows its state by shape: a filled head when pinned, hollow when not."""
    pm = QPixmap(32, 32)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 2.6)
    p.setPen(pen)
    p.setBrush(QColor(color) if filled else Qt.BrushStyle.NoBrush)
    p.drawEllipse(QRectF(9, 3, 14, 14))
    p.drawLine(16, 17, 16, 29)
    p.end()
    return QIcon(pm)


class TitleLabel(QLabel):
    """The note's name. A long one ends in "…" instead of being cut mid-letter."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.setMinimumWidth(24)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.set_full(text)

    def set_full(self, text: str) -> None:
        self.full = text
        self.setToolTip(f"{text}\nDrag to move the note")
        self._fit()

    def _fit(self) -> None:
        self.setText(
            self.fontMetrics().elidedText(self.full, Qt.TextElideMode.ElideRight, self.width())
        )

    def resizeEvent(self, e) -> None:  # noqa: N802
        super().resizeEvent(e)
        self._fit()


class NoteText(QTextEdit):
    """The text: list typing, check boxes that toggle, and paste that keeps only what a
    note can show."""

    activity = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("noteText")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setAcceptRichText(True)
        self.setTabChangesFocus(True)  # Tab moves to the toolbar and back
        self.viewport().setAutoFillBackground(False)
        self.setStyleSheet("QTextEdit#noteText { background: transparent; border: none; }")

    # -- check boxes --
    def toggle_check(self, cursor: QTextCursor | None = None) -> bool:
        c = cursor or self.textCursor()
        fmt = c.blockFormat()
        if fmt.marker() == NO_MARKER:
            return False
        fmt.setMarker(UNCHECKED if fmt.marker() == CHECKED else CHECKED)
        c.setBlockFormat(fmt)
        return True

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt override
        """A click on a check box's mark (left of the line's text) ticks it."""
        if not self.isReadOnly() and event.button() == Qt.MouseButton.LeftButton:
            c = self.cursorForPosition(event.position().toPoint())
            if c.blockFormat().marker() != NO_MARKER:
                line = self.cursorRect(QTextCursor(c.block()))
                if event.position().x() < line.left():
                    self.toggle_check(QTextCursor(c.block()))
                    self.activity.emit()
                    return
        super().mousePressEvent(event)

    # -- list typing: "- ", "1. ", "[ ] " start a list --
    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt override
        from PySide6.QtGui import QKeySequence

        if event.matches(QKeySequence.StandardKey.Copy):
            self.copy_selection()
            return
        if event.matches(QKeySequence.StandardKey.Cut):
            self.copy_selection(cut=True)
            return
        self.activity.emit()
        mods = event.modifiers()
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and mods & (
            Qt.KeyboardModifier.ControlModifier
        ):
            self.toggle_check()
            return
        super().keyPressEvent(event)
        if event.text() == " ":
            self._list_typing()

    def _list_typing(self) -> None:
        c = self.textCursor()
        block = c.block()
        if block.textList() is not None:
            return
        before = block.text()[: c.positionInBlock()]
        style = {
            "- ": QTextListFormat.Style.ListDisc,
            "* ": QTextListFormat.Style.ListDisc,
            "1. ": QTextListFormat.Style.ListDecimal,
            "[ ] ": QTextListFormat.Style.ListDisc,
            "[] ": QTextListFormat.Style.ListDisc,
        }.get(before)
        if style is None:
            return
        c.beginEditBlock()
        c.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        c.movePosition(
            QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor, len(before)
        )
        c.removeSelectedText()
        lst = QTextListFormat()
        lst.setStyle(style)
        c.createList(lst)
        if before.startswith("["):
            fmt = c.blockFormat()
            fmt.setMarker(UNCHECKED)
            c.setBlockFormat(fmt)
        c.endEditBlock()

    # -- paste --
    def insertFromMimeData(self, source) -> None:  # noqa: N802 - Qt override
        """Keep bold, italics, headings and lists; drop colors, fonts, and pictures."""
        if source.hasHtml():
            doc = QTextDocument()
            doc.setHtml(source.html())
            md = clean_markdown(doc.toMarkdown())
            self.textCursor().insertMarkdown(md)
        elif source.hasText():
            text = source.text()
            if _MARKDOWN_LINE.search(text):  # a checklist from Discord, a list from a file
                self.textCursor().insertMarkdown(clean_markdown(text))
            else:
                self.textCursor().insertText(text)

    # -- copy --
    def selection_data(self):
        """The selection for the clipboard: formatting for apps that take it, and Markdown
        as the plain text, so lists and check boxes survive a paste into Discord or a text
        editor. None when nothing is selected."""
        from PySide6.QtCore import QMimeData
        from PySide6.QtGui import QTextDocumentFragment

        c = self.textCursor()
        if not c.hasSelection():
            return None
        frag = QTextDocumentFragment(c)
        data = QMimeData()
        data.setHtml(frag.toHtml())
        data.setText((frag.toMarkdown().strip() or frag.toPlainText()) + "\n")
        return data

    def copy_selection(self, *, cut: bool = False) -> None:
        from PySide6.QtWidgets import QApplication

        data = self.selection_data()
        if data is None:
            return
        QApplication.clipboard().setMimeData(data)
        if cut and not self.isReadOnly():
            self.textCursor().removeSelectedText()

    def contextMenuEvent(self, event) -> None:  # noqa: N802 - Qt override
        menu = self.createStandardContextMenu(event.pos())
        for a in menu.actions():
            name = a.objectName()
            if name in ("edit-copy", "edit-cut"):
                a.triggered.disconnect()
                a.triggered.connect(
                    lambda _=False, c=name == "edit-cut": self.copy_selection(cut=c)
                )
        menu.exec(event.globalPos())
        menu.deleteLater()


class NoteOverlay(QWidget):
    """One note. Works with the overlay manager like the other overlays (geometry in
    `cfg`, arrange mode, Hide All), and is interactive while editing."""

    editing_changed = Signal(bool)
    changed = Signal()  # saved; the notes list may show a new name

    def __init__(self, service, note: Note, folder=None, parent=None) -> None:
        super().__init__(parent)
        self.service = service
        self.note = note
        self.folder = folder  # None: the app's notes folder
        self.key = f"note:{note.id}"
        # What the overlay manager uses (see overlay.Overlay).
        self.manager = None
        self.overlay_name = note.name
        self.suppressed = False
        self.overlap = False
        self.arranging = False
        self.editing = False
        self._return_to = 0  # the window that was in front when editing opened
        self._drag: tuple[str, QPoint, QRect] | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setMinimumSize(MIN_W, MIN_H)
        self.setAccessibleName(f"Note: {note.name}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(GRIP, GRIP, GRIP, GRIP)
        lay.setSpacing(4)
        self.bar = QFrame()
        self.bar.setObjectName("noteBar")
        bl = QHBoxLayout(self.bar)
        bl.setContentsMargins(6, 2, 2, 2)
        bl.setSpacing(2)
        self.title = TitleLabel(note.name)
        self.title.setObjectName("noteTitle")
        self.title.setCursor(Qt.CursorShape.SizeAllCursor)
        bl.addWidget(self.title, 1)
        self.text = NoteText()
        self.buttons: dict[str, QPushButton] = {}
        for key, text, tip, shortcut, fn in (
            ("heading", "H", "Heading", "Ctrl+1", lambda: self.set_heading(1)),
            ("bold", "B", "Bold", "Ctrl+B", self.toggle_bold),
            ("italic", "I", "Italic", "Ctrl+I", self.toggle_italic),
            ("bullets", "•", "Bullets", "Ctrl+Shift+8", lambda: self.make_list("bullets")),
            ("numbers", "1.", "Numbers", "Ctrl+Shift+7", lambda: self.make_list("numbers")),
            ("checks", "☐", "Check boxes", "Ctrl+Shift+9", lambda: self.make_list("checks")),
        ):
            b = QPushButton(text)
            b.setObjectName("noteTool")
            b.setToolTip(f"{tip} ({shortcut})")
            b.setAccessibleName(tip)
            b.setFixedSize(28, 26)
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            b.clicked.connect(fn)
            bl.addWidget(b)
            self.buttons[key] = b
            QShortcut(QKeySequence(shortcut), self, fn)
        QShortcut(QKeySequence("Ctrl+2"), self, lambda: self.set_heading(2))
        QShortcut(QKeySequence("Ctrl+0"), self, lambda: self.set_heading(0))
        self.style_btn = QPushButton("Aa")
        self.style_btn.setObjectName("noteTool")
        self.style_btn.setFixedSize(30, 26)
        self.style_btn.setToolTip("Text size and font")
        self.style_btn.setAccessibleName("Text size and font")
        self.style_btn.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.style_btn.clicked.connect(self._style_menu)
        bl.addWidget(self.style_btn)
        self.emoji_btn = QPushButton("☺")
        self.emoji_btn.setObjectName("noteTool")
        self.emoji_btn.setFixedSize(28, 26)
        self.emoji_btn.setToolTip("Emoji (Win+.)")
        self.emoji_btn.setAccessibleName("Emoji")
        self.emoji_btn.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.emoji_btn.clicked.connect(self.emoji)
        bl.addWidget(self.emoji_btn)
        self.pin = QPushButton()
        self.pin.setObjectName("noteTool")
        self.pin.setFixedSize(28, 26)
        self.pin.setCheckable(True)
        self.pin.setChecked(note.pinned)
        self.pin.toggled.connect(self.set_pinned)
        bl.addWidget(self.pin)
        done = QPushButton("✕")
        done.setObjectName("noteTool")
        done.setFixedSize(28, 26)
        done.setToolTip("Close editing (Esc)")
        done.setAccessibleName("Close editing")
        done.clicked.connect(self.stop_editing)
        bl.addWidget(done)
        lay.addWidget(self.bar)
        lay.addWidget(self.text, 1)
        self._show_pin()

        if note.html:
            self.text.setHtml(note.html)
        self._apply_look()
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(SAVE_MS)
        self.save_timer.timeout.connect(self.save)
        self.text.textChanged.connect(self.save_timer.start)
        self.idle = QTimer(self)
        self.idle.setSingleShot(True)
        self.idle.setInterval(IDLE_S * 1000)
        self.idle.timeout.connect(self.stop_editing)
        self.text.activity.connect(self._active)
        for w in (self.bar, self.title):
            w.installEventFilter(self)
        self._set_interactive(False)
        self.setGeometry(self.saved_geometry())

    # -- the overlay manager's side --
    @property
    def cfg(self) -> dict:
        return self.note.cfg

    @property
    def status(self) -> str:
        """Hide All brings back a note that was showing (pinned)."""
        return "pinned" if self.note.pinned and not self.editing else "idle"

    def saved_geometry(self) -> QRect:
        g = self.cfg.get("geometry")
        if isinstance(g, (list, tuple)) and len(g) == 4:
            return self.fit(QRect(int(g[0]), int(g[1]), max(MIN_W, g[2]), max(MIN_H, g[3])))
        return self.fit(QRect(80, 160, 400, 240))

    def fit(self, r: QRect) -> QRect:
        from dudecmd.ui.overlay import fit_on_screen

        screens_ok = fit_on_screen(r, height=r.height())
        if screens_ok == r:
            return r
        return QRect(80, 160, r.width(), r.height())

    def settings_changed(self) -> None:
        self._apply_look()
        self.update()

    def arrange(self, bar: bool = True) -> None:
        """Arrange All: shown and movable, like the others. A note moves by its toolbar or
        its edges in editing too, so there's no bar of its own."""
        self.arranging = True
        self.setGeometry(self.saved_geometry())
        self._set_interactive(True)
        self.text.setReadOnly(True)
        self.show()
        self.raise_()
        self.update()

    def end_arrange(self, quiet: bool = False) -> None:
        if not self.arranging:
            return
        self.arranging = False
        self.overlap = False
        self._keep_geometry()
        self._set_interactive(self.editing)
        self.text.setReadOnly(not self.editing)
        self._show_or_hide()

    # -- editing --
    def start_editing(self) -> None:
        if self.editing:
            return
        from dudecmd import system

        self._return_to = system.active_window()
        self.editing = True
        self.text.setReadOnly(False)
        self._set_interactive(True)
        self.setGeometry(self.saved_geometry())
        self.show()
        self.raise_()
        self.activateWindow()
        self.text.setFocus()
        self.idle.start()
        self.update()
        self.editing_changed.emit(True)

    def stop_editing(self) -> None:
        if not self.editing:
            return
        self.editing = False
        self.idle.stop()
        self.text.setReadOnly(True)
        self._keep_geometry()
        self.save()
        self._set_interactive(False)
        self._show_or_hide()
        if self.manager is None or not self.manager.anything_editing():
            self._give_focus_back()
        self.update()
        self.editing_changed.emit(False)

    def toggle_editing(self) -> None:
        if self.editing:
            self.stop_editing()
        else:
            self.start_editing()

    def _give_focus_back(self) -> None:
        from dudecmd import system

        if self._return_to:
            system.focus_window(self._return_to)
        self._return_to = 0

    def _active(self) -> None:
        if self.editing:
            self.idle.start()

    def set_pinned(self, on: bool) -> None:
        self.note.pinned = on
        self._show_pin()
        self.save()

    def _show_pin(self) -> None:
        on = self.note.pinned
        self.pin.setIcon(pin_icon(on, getattr(self, "ink", PALETTE["text"])))
        tip = (
            "Pinned: stays on screen while you play"
            if on
            else "Not pinned: hides when you close editing"
        )
        self.pin.setToolTip(tip)
        self.pin.setAccessibleName(tip)

    # -- dictation (spec 7A.6, E5) --
    def write_at_cursor(self, words: str) -> None:
        """What was said, typed where the cursor is, with a space before it if needed."""
        c = self.text.textCursor()
        before = c.block().text()[: c.positionInBlock()]
        if before and not before[-1].isspace():
            words = " " + words
        c.insertText(words)
        self.text.setTextCursor(c)
        self.save_timer.start()
        self._active()

    def add_line(self, words: str) -> None:
        """A new line at the end. In a list it's the next item (a new check box in a
        checklist); after a heading it's ordinary text."""
        doc = self.text.document()
        c = QTextCursor(doc)
        c.movePosition(QTextCursor.MoveOperation.End)
        last = c.block()
        if last.text().strip():
            fmt = QTextBlockFormat(last.blockFormat())
            if fmt.headingLevel():
                fmt = QTextBlockFormat()
            if fmt.marker() == CHECKED:
                fmt.setMarker(UNCHECKED)
            c.insertBlock(fmt, QTextCharFormat())
            if last.textList() is not None and c.block().textList() is None:
                last.textList().add(c.block())
        if words.endswith(".") and c.block().textList() is not None:
            words = words[:-1]  # list items read better without the full stop
        c.insertText(words)
        self.save()
        self.peek()

    def peek(self, seconds: float = 5.0) -> None:
        """Show a hidden note for a moment, so the player sees the words landed."""
        if self.isVisible() or self.suppressed:
            return
        self.setGeometry(self.saved_geometry())
        self.show()
        QTimer.singleShot(int(seconds * 1000), self._peek_done)

    def _peek_done(self) -> None:
        if not self.editing:
            self._show_or_hide()

    def _show_or_hide(self) -> None:
        if self.note.pinned and not self.suppressed:
            self.show()
        else:
            self.hide()

    def show_pinned(self) -> None:
        """At start, and after Hide All: a pinned note comes back on its own."""
        self._show_or_hide()

    def _set_interactive(self, on: bool) -> None:
        visible = self.isVisible()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.NoDropShadowWindowHint
            | (Qt.WindowType.Widget if on else Qt.WindowType.WindowDoesNotAcceptFocus)
            | (Qt.WindowType.Widget if on else Qt.WindowType.WindowTransparentForInput)
        )
        self.bar.setVisible(on and not self.arranging)
        if visible:
            self.show()

    # -- formatting --
    def _merge(self, fmt: QTextCharFormat) -> None:
        c = self.text.textCursor()
        if not c.hasSelection():
            c.select(QTextCursor.SelectionType.WordUnderCursor)
        c.mergeCharFormat(fmt)
        self.text.mergeCurrentCharFormat(fmt)
        self._active()

    def toggle_bold(self) -> None:
        fmt = QTextCharFormat()
        bold = self.text.fontWeight() < QFont.Weight.Bold
        fmt.setFontWeight(QFont.Weight.Bold if bold else QFont.Weight.Normal)
        self._merge(fmt)

    def toggle_italic(self) -> None:
        fmt = QTextCharFormat()
        fmt.setFontItalic(not self.text.fontItalic())
        self._merge(fmt)

    def set_heading(self, level: int) -> None:
        """1 and 2: headings; 0: body text."""
        c = self.text.textCursor()
        c.beginEditBlock()
        bf = c.blockFormat()
        bf.setHeadingLevel(level)
        c.setBlockFormat(bf)
        c.select(QTextCursor.SelectionType.BlockUnderCursor)
        cf = QTextCharFormat()
        base = float(self.note.look.get("size", 11))
        cf.setFontPointSize({1: base * 1.6, 2: base * 1.3}.get(level, base))
        cf.setFontWeight(QFont.Weight.Bold if level else QFont.Weight.Normal)
        c.mergeCharFormat(cf)
        c.endEditBlock()
        self._active()

    def make_list(self, kind: str) -> None:
        """bullets, numbers, or checks. The same kind again takes the list away."""
        c = self.text.textCursor()
        c.beginEditBlock()
        current = c.currentList()
        bf = c.blockFormat()
        is_checks = bf.marker() != NO_MARKER
        same = current is not None and (
            (kind == "checks" and is_checks)
            or (
                kind == "numbers"
                and not is_checks
                and current.format().style() == QTextListFormat.Style.ListDecimal
            )
            or (
                kind == "bullets"
                and not is_checks
                and current.format().style() == QTextListFormat.Style.ListDisc
            )
        )
        if same:
            current.remove(c.block())
            bf = c.blockFormat()
            bf.setMarker(NO_MARKER)
            bf.setIndent(0)
            c.setBlockFormat(bf)
        else:
            lst = QTextListFormat()
            lst.setStyle(
                QTextListFormat.Style.ListDecimal
                if kind == "numbers"
                else QTextListFormat.Style.ListDisc
            )
            if current is not None:
                current.setFormat(lst)
            else:
                c.createList(lst)
            bf = c.blockFormat()
            bf.setMarker(UNCHECKED if kind == "checks" else NO_MARKER)
            c.setBlockFormat(bf)
        c.endEditBlock()
        self._active()

    def _style_menu(self) -> None:
        from PySide6.QtWidgets import QMenu

        m = QMenu(self)
        size = int(self.text.fontPointSize() or self.note.look.get("size", 11))
        for name, pt in SIZES:
            a = m.addAction(name)
            a.setCheckable(True)
            a.setChecked(pt == size)
            a.triggered.connect(lambda _=False, p=pt: self.set_size(p))
        m.addSeparator()
        current = self.text.currentFont().family()
        for fam in note_fonts():
            a = m.addAction(fam)
            a.setCheckable(True)
            a.setChecked(fam == current)
            a.setFont(QFont(fam))
            a.triggered.connect(lambda _=False, f=fam: self.set_font(f))
        m.addSeparator()
        m.addAction("Note Look").triggered.connect(self.edit_look)
        m.addAction("Copy Note").triggered.connect(self.copy_all)
        m.exec(self.style_btn.mapToGlobal(self.style_btn.rect().bottomLeft()))
        self._active()

    def copy_all(self) -> None:
        """The whole note to the clipboard: formatted, with Markdown as the plain text."""
        from PySide6.QtCore import QMimeData
        from PySide6.QtWidgets import QApplication

        self.save()
        data = QMimeData()
        data.setHtml(self.note.html)
        data.setText(self.note.markdown.strip() + "\n")
        QApplication.clipboard().setMimeData(data)

    def edit_look(self, parent=None) -> None:
        """Background, opacity and font for the whole note."""
        from dudecmd.ui.overlays.note_look import NoteLookDialog

        self.idle.stop()  # editing stays open while the dialog is up
        NoteLookDialog(self, parent).exec()
        self._active()

    def set_size(self, pt: int) -> None:
        """The selection's size, or the whole note's when nothing is selected."""
        if self.text.textCursor().hasSelection():
            fmt = QTextCharFormat()
            fmt.setFontPointSize(pt)
            self._merge(fmt)
        else:
            self.note.look["size"] = pt
            self._apply_look()
            self.save_timer.start()

    def set_font(self, family: str) -> None:
        if self.text.textCursor().hasSelection():
            fmt = QTextCharFormat()
            fmt.setFontFamilies([family])
            self._merge(fmt)
        else:
            self.note.look["font"] = family
            self._apply_look()
            self.save_timer.start()

    def emoji(self) -> None:
        """The system's own emoji picker, into this note."""
        from PySide6.QtWidgets import QToolTip

        from dudecmd import system

        if not self.editing:
            self.start_editing()
        self.activateWindow()
        self.text.setFocus()
        if not system.open_emoji_picker():
            QToolTip.showText(
                self.emoji_btn.mapToGlobal(self.emoji_btn.rect().bottomLeft()),
                "Your desktop has no emoji picker Void Command can open. Paste emoji instead.",
                self.emoji_btn,
            )
        self._active()

    # -- look and saving --
    def _apply_look(self) -> None:
        from dudecmd.ui.access import TEXT_SIZES, access, high_contrast

        look = self.note.look
        f = QFont(look.get("font") or "Lato")
        # Settings › Accessibility › Text size, on top of the note's own size.
        scale = TEXT_SIZES.get(access(self.service.config).get("text_size", "normal"), 1.0)
        f.setPointSizeF(float(look.get("size", 11)) * scale)
        self.text.document().setDefaultFont(f)
        self._hc = high_contrast(self.service.config)
        color = PALETTE["text"] if self._hc else (look.get("text") or PALETTE["text"])
        self.text.setStyleSheet(
            f"QTextEdit#noteText {{ background: transparent; border: none; color: {color}; }}"
        )
        # The toolbar follows the text color, so it reads on a light note too.
        self.ink = color
        hover = QColor(color)
        hover.setAlpha(40)
        line = QColor(color)
        line.setAlpha(60)
        self.bar.setStyleSheet(
            f"QFrame#noteBar {{ border-bottom: 1px solid {line.name(QColor.NameFormat.HexArgb)}; }}"
            f"QLabel#noteTitle, QPushButton#noteTool {{ color: {color}; }}"
            f"QPushButton#noteTool:hover {{ background: {hover.name(QColor.NameFormat.HexArgb)}; }}"
        )
        if hasattr(self, "pin"):
            self._show_pin()

    def _background(self) -> QColor:
        if getattr(self, "_hc", False):  # High Contrast wins over the note's own look
            c = QColor(PALETTE["background"])
            c.setAlphaF(1.0)
            return c
        c = QColor(self.note.look.get("background") or "#14121C")
        c.setAlphaF(max(0.0, min(1.0, float(self.note.look.get("opacity", 0.85)))))
        return c

    def rename(self, name: str) -> None:
        name = " ".join(name.split()) or "Note"
        self.note.name = self.overlay_name = name
        self.title.set_full(name)
        self.setAccessibleName(f"Note: {name}")
        self.save()

    def _keep_geometry(self) -> None:
        g = self.geometry()
        self.cfg["geometry"] = [g.x(), g.y(), g.width(), g.height()]

    def save(self) -> None:
        self.save_timer.stop()
        doc = self.text.document()
        self.note.html = doc.toHtml()
        self.note.markdown = doc.toMarkdown()
        if self.isVisible():
            self._keep_geometry()
        save_note(self.note, self.folder)
        self.changed.emit()

    # -- events --
    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt override
        if event.key() == Qt.Key.Key_Escape:
            if self.arranging and self.manager is not None and self.manager.arranging_all:
                self.manager.end_arrange_all()
            else:
                self.stop_editing()
            return
        super().keyPressEvent(event)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt override
        """The toolbar's empty space and the note's name move the note."""
        t = event.type()
        if t == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            self._drag = ("", QCursor.pos(), self.geometry())
            return True
        if t == QEvent.Type.MouseMove and self._drag is not None:
            self._move_drag()
            return True
        if t == QEvent.Type.MouseButtonRelease and self._drag is not None:
            self._drag = None
            self._keep_geometry()
            self.save_timer.start()
            return True
        return super().eventFilter(obj, event)

    def _edge(self, pos: QPoint) -> str:
        w, h = self.width(), self.height()
        e = ""
        if pos.y() < GRIP:
            e += "t"
        elif pos.y() > h - GRIP:
            e += "b"
        if pos.x() < GRIP:
            e += "l"
        elif pos.x() > w - GRIP:
            e += "r"
        return e

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt override
        if event.button() != Qt.MouseButton.LeftButton or not (self.editing or self.arranging):
            return
        self._drag = (self._edge(event.position().toPoint()), QCursor.pos(), self.geometry())

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt override
        self._active()
        if not (self.editing or self.arranging):
            return
        if self._drag is None:
            from dudecmd.ui.overlay import Overlay

            self.setCursor(Overlay.CURSORS[self._edge(event.position().toPoint())])
            return
        self._move_drag()

    def _move_drag(self) -> None:
        from dudecmd.ui.overlay import resize_rect

        edge, start, g0 = self._drag
        d = QCursor.pos() - start
        r = resize_rect(g0, edge, d.x(), d.y())
        if r.width() < MIN_W or r.height() < MIN_H:
            return
        if self.manager is not None and self.manager.arranging_all:
            r = self.manager.snap(self, r, edge)
        self.setGeometry(r)
        if self.manager is not None:
            self.manager.moved()

    def mouseReleaseEvent(self, _event) -> None:  # noqa: N802 - Qt override
        if self._drag is not None:
            self._drag = None
            self._keep_geometry()
            self.save_timer.start()

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, RADIUS, RADIUS)
        p.fillPath(path, self._background())
        if self.overlap:
            p.setPen(QPen(QColor(PALETTE["warning"]), 2))
        elif self.editing or self.arranging:
            p.setPen(QPen(QColor(PALETTE["accent"]), 1))  # interactive: a 1 px accent edge
        else:
            p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(path)
        if self.arranging and self.manager is not None and self.manager.arranging_all:
            p.setPen(QColor(PALETTE["warning"] if self.overlap else PALETTE["text"]))
            p.setFont(QFont(self.note.look.get("font") or "Lato", 8))
            label = self.overlay_name + ("  ·  Covers another overlay" if self.overlap else "")
            p.drawText(
                r.adjusted(14, 0, -14, -6),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom,
                label,
            )
        p.end()

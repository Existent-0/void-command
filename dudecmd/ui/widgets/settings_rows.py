"""The pieces Settings is built from: a switch, a setting row and a quiet group of rows.

A row is the setting's name, an optional one-line hint under it, and its control on the
right. Rows sit in a group: a soft box with a heading above it and hairlines between the
rows. A row with › opens a page of its own.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dudecmd.ui.widgets.common import PALETTE, join_segments, label
from dudecmd.ui.widgets.rows import set_icon

ROW_MARGINS = (14, 9, 14, 9)
DIM = 0.55  # a group the current choice doesn't use


def _color(key: str, fallback: str) -> QColor:
    if key in PALETTE:
        return QColor(PALETTE[key])
    from dudecmd.ui.theme import derived_colors

    return QColor(derived_colors(PALETTE).get(key, fallback))


class Switch(QCheckBox):
    """An on/off switch. Underneath it's a tick box, so isChecked, toggled and screen
    readers all work as before; it only draws itself as a sliding switch."""

    def __init__(self, name: str = "", checked: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.setAccessibleName(name)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # Tab reaches it; a click doesn't leave a focus ring behind.
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def _track(self) -> QSize:
        h = max(20, round(self.fontMetrics().height() * 1.25))
        return QSize(round(h * 1.75), h)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt name
        t = self._track()
        return QSize(t.width() + 6, t.height() + 6)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt name
        return self.sizeHint()

    def hitButton(self, pos) -> bool:  # noqa: N802 - Qt name
        return self.rect().contains(pos)

    def paintEvent(self, _e) -> None:  # noqa: N802 - Qt name
        t = self._track()
        r = QRectF(
            (self.width() - t.width()) / 2, (self.height() - t.height()) / 2, t.width(), t.height()
        )
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.45)
        on = self.isChecked()
        hot = self.underMouse() and self.isEnabled()
        radius = r.height() / 2
        if self.hasFocus():
            p.setPen(QPen(_color("accent_light", "#B497E0"), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(-2.5, -2.5, 2.5, 2.5), radius + 2.5, radius + 2.5)
        if on:
            fill = _color("accent", "#7851A9")
            edge = _color("accent_light", "#B497E0") if hot else fill
        else:
            fill = _color("raised", "#221D2E")
            edge = _color("accent", "#7851A9") if hot else _color("field_border", "#665E7A")
        p.setPen(QPen(edge, 1))
        p.setBrush(fill)
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
        d = r.height() - 6
        x = r.right() - 3 - d if on else r.left() + 3
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF") if on else _color("muted", "#9D96AE"))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))
        p.end()


class SettingRow(QFrame):
    """One setting: its name and hint on the left, its controls on the right.

    `below` goes under the whole row, full width (a list of keys, a tip). `opens` makes
    the row a link to a page of its own, with › on the right."""

    def __init__(
        self,
        name: str,
        hint: str | QWidget = "",
        *controls: QWidget,
        below: QWidget | None = None,
        opens: Callable[[], None] | None = None,
        keywords: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("settingRow")
        self.name = name
        self.keywords = keywords
        self._opens = opens
        # Every piece is placed inside the row before it's shown or hidden. A label shown
        # while it has no parent counts as a window of its own: Windows makes a real one
        # and throws it away, about 30 ms a row (Settings took seconds to open).
        outer = QVBoxLayout(self)
        outer.setContentsMargins(*ROW_MARGINS)
        outer.setSpacing(8)
        has_line = bool(name or controls or opens is not None)
        line = QHBoxLayout()
        line.setSpacing(10)
        if has_line:
            outer.addLayout(line)
        text = QVBoxLayout()
        text.setSpacing(2)
        line.addLayout(text, 1)
        text.addStretch(1)  # name and hint stay together beside a tall control
        self.name_label = label(name, "rowName", wrap=True)
        self.name_label.setParent(self)
        self.hint_label = label("", "rowHint", wrap=True)
        self.hint_label.setParent(self)
        text.addWidget(self.name_label)
        if isinstance(hint, QWidget):
            text.addWidget(hint, 0, Qt.AlignmentFlag.AlignLeft)
        text.addWidget(self.hint_label)
        text.addStretch(1)
        if isinstance(hint, QWidget):
            self.hint_label.setVisible(False)
        else:
            self.set_hint(hint)
        for c in controls:
            line.addWidget(c, 0, Qt.AlignmentFlag.AlignVCenter)
        if opens is not None:
            self.chevron = QPushButton("", self)
            self.chevron.setObjectName("rowChevron")
            set_icon(self.chevron, "chevron-right")
            self.chevron.setIconSize(QSize(16, 16))
            self.chevron.setFixedSize(28, 28)
            self.chevron.setAccessibleName(f"Open {name}")
            self.chevron.setCursor(Qt.CursorShape.PointingHandCursor)
            self.chevron.clicked.connect(opens)
            line.addWidget(self.chevron, 0, Qt.AlignmentFlag.AlignVCenter)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        if name and controls:
            first = controls[0]
            if not first.accessibleName():
                first.setAccessibleName(name)
            self.name_label.setBuddy(first)
        if not has_line:  # just the widget below: no empty line above it
            self.name_label.setVisible(False)
            self.hint_label.setVisible(False)
        if below is not None:
            outer.addWidget(below)
        self.below = below

    def set_hint(self, text: str) -> None:
        rich = "<b>" in text or "<a " in text
        self.hint_label.setTextFormat(Qt.TextFormat.RichText if rich else Qt.TextFormat.PlainText)
        self.hint_label.setText(text)
        self.hint_label.setVisible(bool(text))

    def hint(self) -> str:
        return self.hint_label.text()

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802 - Qt name
        if self._opens is not None and e.button() == Qt.MouseButton.LeftButton:
            self._opens()
            return
        super().mouseReleaseEvent(e)


class SettingsGroup(QWidget):
    """A heading over a soft box of rows, with hairlines between them."""

    def __init__(self, title: str = "", parent: QWidget | None = None) -> None:
        # Made inside its page, never on its own: a widget with no parent is styled as a
        # window of its own, which is slow.
        super().__init__(parent)
        self.setObjectName("settingsGroupBox")
        self.title = title
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.heading = label(title, "groupTitle")
        # Beside the heading while the group is folded away: why it's not shown.
        self.caption = label("", "muted")
        self.caption.setVisible(False)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(10)
        head.addWidget(self.heading)
        head.addWidget(self.caption, 0, Qt.AlignmentFlag.AlignBottom)
        head.addStretch(1)
        lay.addLayout(head)
        self.heading.setVisible(bool(title))
        self.box = QFrame(self)
        self.box.setObjectName("settingsGroup")
        self._rows = QVBoxLayout(self.box)
        self._rows.setContentsMargins(1, 1, 1, 1)
        self._rows.setSpacing(0)
        lay.addWidget(self.box)
        self.rows: list[SettingRow] = []
        self._after_box = QWidget(self)  # notes under the box; folded away with it
        self._after = QVBoxLayout(self._after_box)
        self._after.setContentsMargins(2, 0, 2, 0)
        self._after.setSpacing(4)
        lay.addWidget(self._after_box)

    def add(self, row: SettingRow) -> SettingRow:
        row.setProperty("divider", bool(self.rows))
        self.rows.append(row)
        self._rows.addWidget(row)
        row.group = self  # type: ignore[attr-defined]
        return row

    def row(self, *args, **kw) -> SettingRow:
        return self.add(SettingRow(*args, parent=self.box, **kw))

    def note(self, widget: QWidget) -> QWidget:
        """A line under the box (a warning, say)."""
        self._after.addWidget(widget)
        return widget

    def set_dim(self, dim: bool, folded: str = "") -> None:
        """Grayed out and switched off: the current choice doesn't use these. With
        `folded`, the rows are folded away instead, leaving the heading and that short
        caption beside it ("Not available with Open Mic")."""
        self.box.setEnabled(not dim)
        fold = dim and bool(folded)
        self.box.setVisible(not fold)
        self._after_box.setVisible(not fold)
        self.caption.setText(folded if fold else "")
        self.caption.setVisible(fold)
        if fold:
            self.setGraphicsEffect(None)
            self.heading.setEnabled(False)
            self.setProperty("dim", dim)
            return
        self.heading.setEnabled(True)
        if dim:
            if not isinstance(self.graphicsEffect(), QGraphicsOpacityEffect):
                fade = QGraphicsOpacityEffect(self)
                fade.setOpacity(DIM)
                self.setGraphicsEffect(fade)
        else:
            self.setGraphicsEffect(None)
        self.setProperty("dim", dim)

    def is_dim(self) -> bool:
        return bool(self.property("dim"))


class LinkButton(QPushButton):
    """A word in the link color that does something: Edit…, Change, Reset This Page."""

    def __init__(self, text: str, tip: str = "") -> None:
        super().__init__(text)
        self.setObjectName("rowLink")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if tip:
            self.setToolTip(tip)


class Segments(QWidget):
    """A few choices side by side, one picked (How You Talk)."""

    picked = Signal(str)

    def __init__(self, choices: list[tuple[str, str]]) -> None:
        from PySide6.QtWidgets import QButtonGroup

        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for i, (key, text) in enumerate(choices):
            b = QPushButton(text)
            b.setObjectName("segment")
            b.setProperty(
                "edge", "first" if i == 0 else "last" if i == len(choices) - 1 else "middle"
            )
            b.setCheckable(True)
            b.setMinimumHeight(32)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.toggled.connect(lambda on, k=key: on and self.picked.emit(k))
            self.group.addButton(b)
            lay.addWidget(b, 1)
            self.buttons[key] = b
        join_segments(self.group)


def back_link(text: str, go: Callable[[], None]) -> QPushButton:
    b = LinkButton(f"‹ {text}")
    b.setObjectName("backLink")
    b.clicked.connect(go)
    return b


__all__ = [
    "LinkButton",
    "Segments",
    "SettingRow",
    "SettingsGroup",
    "Switch",
    "back_link",
]

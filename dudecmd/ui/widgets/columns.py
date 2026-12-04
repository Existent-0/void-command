"""List headers with visible column dividers you can drag, and a small menu to show or
hide columns.

The first column of the action list stretches to fill the room, which Qt won't let you
drag. Here every divider works: dragging the one after a stretching column resizes the
column on its other side instead, so the line still follows the mouse.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QAction, QColor, QPainter
from PySide6.QtWidgets import QHeaderView, QMenu, QToolButton, QTreeWidget

from dudecmd.ui.widgets.rows import _c, _mix, set_icon

GRAB = 4  # how close to a divider the mouse has to be, in pixels


class ColumnHeader(QHeaderView):
    """A header with a faint divider between columns, brighter under the mouse."""

    def __init__(self, parent=None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setMouseTracking(True)
        self.setSectionsClickable(False)
        self.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.setHighlightSections(False)
        self._hover = -1  # the section whose right-hand divider is under the mouse
        self._drag: tuple[int, int, int] | None = None  # (section to resize, start x, width)

    # -- where the dividers are --
    def _visible(self) -> list[int]:
        return [
            self.logicalIndex(v)
            for v in range(self.count())
            if not self.isSectionHidden(self.logicalIndex(v))
        ]

    def divider_at(self, x: int) -> int:
        """The section whose right edge is at x (give or take GRAB), not counting the
        last one, or -1."""
        shown = self._visible()
        for s in shown[:-1]:
            edge = self.sectionViewportPosition(s) + self.sectionSize(s)
            if abs(x - edge) <= GRAB:
                return s
        return -1

    def _next(self, section: int) -> int:
        shown = self._visible()
        i = shown.index(section)
        return shown[i + 1] if i + 1 < len(shown) else -1

    # -- painting --
    def paintSection(self, painter: QPainter, rect: QRect, logical: int) -> None:  # noqa: N802
        painter.save()
        super().paintSection(painter, rect, logical)
        painter.restore()
        shown = self._visible()
        if not shown or logical == shown[-1]:
            return
        hot = logical == (self._drag_from if self._drag is not None else self._hover)
        faint = _mix(_c("border", "#2A2535"), _c("muted", "#9D96AE"), 0.25)
        color = _c("accent_light", "#B497E0") if hot else faint
        x = rect.right()
        pad = 7 if hot else 9
        painter.save()
        painter.setPen(QColor(color))
        painter.drawLine(QPoint(x, rect.top() + pad), QPoint(x, rect.bottom() - pad))
        painter.restore()

    # -- dragging --
    def _resizable(self, section: int) -> bool:
        return self.sectionResizeMode(section) == QHeaderView.ResizeMode.Interactive

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        x = int(event.position().x())
        if self._drag is not None:
            section, start, width = self._drag
            sign = -1 if section != self._drag_from else 1
            want = max(self.minimumSectionSize(), width + sign * (x - start))
            self.resizeSection(section, want)
            return
        hover = self.divider_at(x)
        if hover != self._hover:
            self._hover = hover
            self.viewport().update()
        if hover >= 0:
            self.setCursor(Qt.CursorShape.SplitHCursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        s = self.divider_at(int(event.position().x()))
        if event.button() == Qt.MouseButton.LeftButton and s >= 0:
            # Resize the column on the left of the divider if it can be; otherwise the one
            # on the right, the other way round.
            target = s if self._resizable(s) else self._next(s)
            if target >= 0 and self._resizable(target):
                self._drag_from = s
                self._drag = (target, int(event.position().x()), self.sectionSize(target))
                self.viewport().update()
                return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._drag is not None:
            self._drag = None
            self.viewport().update()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if self.divider_at(int(event.position().x())) >= 0:
            return  # Qt would shrink a column to its contents; that's rarely wanted here
        super().mouseDoubleClickEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        if self._hover >= 0 and self._drag is None:
            self._hover = -1
            self.viewport().update()
        self.unsetCursor()
        super().leaveEvent(event)

    _drag_from = -1


class ColumnsButton(QToolButton):
    """A small icon button with a menu of the columns that can be shown or hidden."""

    changed = Signal(list)  # the hidden columns' header names

    def __init__(self, tree: QTreeWidget, optional: list[int], hidden: list[str] | None = None,
                 parent=None) -> None:  # fmt: skip
        super().__init__(parent)
        self.tree = tree
        self.setObjectName("columnsButton")
        set_icon(self, "columns")
        self.setToolTip("Show or Hide Columns")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu_ = QMenu(self)
        self.menu_.setObjectName("columnsMenu")
        title = self.menu_.addAction("Columns")
        title.setEnabled(False)
        self.actions_: dict[int, QAction] = {}
        names = {i: tree.headerItem().text(i) for i in range(tree.columnCount())}
        hidden = set(hidden or [])
        for col in optional:
            act = self.menu_.addAction(names[col])
            act.setCheckable(True)
            act.setChecked(names[col] not in hidden)
            act.toggled.connect(lambda on, c=col: self._toggle(c, on))
            self.actions_[col] = act
            tree.setColumnHidden(col, names[col] in hidden)
        self.setMenu(self.menu_)
        # Right-clicking the header opens the same menu.
        header = tree.header()
        header.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        header.customContextMenuRequested.connect(
            lambda pos: self.menu_.popup(header.mapToGlobal(pos))
        )

    def _toggle(self, col: int, on: bool) -> None:
        self.tree.setColumnHidden(col, not on)
        self.changed.emit(self.hidden())

    def hidden(self) -> list[str]:
        return [a.text() for a in self.actions_.values() if not a.isChecked()]

"""The Settings sidebar: the pages, and under the open page, its sections.

Click a page to open it and see what's on it. Click a section to jump straight to it. As
you scroll a page, the section you're in lights up. Rows are counted by page, like a plain
list (item(row), currentRow(), currentRowChanged), so callers don't need to know about
the sections.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QScrollArea, QStackedWidget, QTreeWidget, QTreeWidgetItem

from dudecmd.ui.widgets.rows import style_tree

SECTION_GAP = 8  # a jumped-to section sits this far below the top of the page


class _Item(QTreeWidgetItem):
    def text(self, column: int = 0) -> str:  # list-style item.text()
        return super().text(column)


class SettingsNav(QTreeWidget):
    currentRowChanged = Signal(int)  # noqa: N815 - the page, as QListWidget names it

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("settingsNav")
        self.setHeaderHidden(True)
        self.setColumnCount(1)
        self.setRootIsDecorated(False)
        self.setIndentation(14)
        self.setExpandsOnDoubleClick(False)
        self.setUniformRowHeights(False)
        style_tree(self)
        self._row = -1
        self._quiet = False  # changing the highlight ourselves: don't jump
        self._stack: QStackedWidget | None = None
        self._cards: dict[int, list] = {}
        self.currentItemChanged.connect(self._changed)

    # -- like a QListWidget --
    def addItem(self, text: str) -> _Item:  # noqa: N802
        it = _Item([text])
        self.addTopLevelItem(it)
        return it

    def count(self) -> int:
        return self.topLevelItemCount()

    def item(self, row: int) -> _Item | None:
        return self.topLevelItem(row)

    def currentRow(self) -> int:  # noqa: N802
        return self._row

    def setCurrentRow(self, row: int) -> None:  # noqa: N802
        it = self.topLevelItem(row)
        if it is not None:
            self.setCurrentItem(it)

    # -- sections --
    def add_sections(self, stack: QStackedWidget) -> None:
        """List the boxed sections of every page in the stack under its page name."""
        self._stack = stack
        small = QFont(self.font())
        small.setPointSizeF(max(7.0, small.pointSizeF() - 1))
        for row in range(self.count()):
            area = stack.widget(row)
            page = area.widget() if isinstance(area, QScrollArea) else area
            titles = [lb for lb in page.findChildren(QLabel) if lb.objectName() == "cardTitle"]
            if len(titles) < 2:
                continue  # one box: nothing to pick between
            self._cards[row] = [lb.parentWidget() for lb in titles]
            parent = self.topLevelItem(row)
            for lb in titles:
                child = _Item([lb.text()])
                child.setFont(0, small)
                child.setData(0, Qt.ItemDataRole.UserRole, "section")
                parent.addChild(child)
            if isinstance(area, QScrollArea):
                bar = area.verticalScrollBar()
                bar.valueChanged.connect(lambda _v, r=row: self._follow(r))
                bar.sliderMoved.connect(lambda _v, r=row: self._follow(r))

    def sections(self, row: int) -> list[str]:
        it = self.topLevelItem(row)
        return [it.child(i).text(0) for i in range(it.childCount())] if it else []

    def jump(self, row: int, index: int) -> None:
        """Show section index of page row (-1: the top of the page)."""
        self.setCurrentRow(row)
        it = self.topLevelItem(row)
        if 0 <= index < it.childCount():
            self.setCurrentItem(it.child(index))

    # -- inside --
    def _changed(self, cur, _prev) -> None:
        if cur is None:
            return
        parent = cur.parent()
        row = self.indexOfTopLevelItem(parent or cur)
        if row != self._row:
            self._row = row
            for i in range(self.count()):  # only the open page shows its sections
                top = self.topLevelItem(i)
                top.setExpanded(i == row)
                if i == row:
                    self._hide_missing(i)
            self.currentRowChanged.emit(row)
        if not self._quiet:
            index = parent.indexOfChild(cur) if parent is not None else -1
            QTimer.singleShot(0, lambda: self._scroll_to(row, index))

    def _hide_missing(self, row: int) -> None:
        """Sections switched off on this page (e.g. Windows-only ones) aren't listed."""
        top, cards = self.topLevelItem(row), self._cards.get(row, [])
        area = self._stack.widget(row) if self._stack else None
        page = area.widget() if isinstance(area, QScrollArea) else area
        for i, card in enumerate(cards):
            top.child(i).setHidden(page is not None and not card.isVisibleTo(page))

    def _area(self, row: int) -> QScrollArea | None:
        area = self._stack.widget(row) if self._stack else None
        return area if isinstance(area, QScrollArea) else None

    def _scroll_to(self, row: int, index: int) -> None:
        area = self._area(row)
        if area is None:
            return
        bar = area.verticalScrollBar()
        y = 0
        if index >= 0:
            card = self._cards[row][index]
            y = max(0, card.mapTo(area.widget(), QPoint(0, 0)).y() - SECTION_GAP)
        self._jumping = True
        bar.setValue(y)
        self._jumping = False

    def _follow(self, row: int) -> None:
        """Scrolling by hand: light up the section in view."""
        if row != self._row or getattr(self, "_jumping", False) or row not in self._cards:
            return
        area = self._area(row)
        bar = area.verticalScrollBar()
        top = self.topLevelItem(row)
        line = bar.value() + area.viewport().height() // 3
        index = -1
        for i, card in enumerate(self._cards[row]):
            if top.child(i).isHidden():
                continue
            y = card.mapTo(area.widget(), QPoint(0, 0)).y()
            if y <= line or bar.value() >= bar.maximum() > 0 and i == len(self._cards[row]) - 1:
                index = i
        if bar.value() <= 0:
            index = -1
        want = top if index < 0 else top.child(index)
        if self.currentItem() is not want:
            self._quiet = True
            self.setCurrentItem(want)
            self._quiet = False

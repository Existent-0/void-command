"""Pick which sequences to export or import: one, a few, or all of them."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from dudecmd.ui.widgets.common import label, row

INDEX_ROLE = Qt.ItemDataRole.UserRole
SEARCH_ROLE = Qt.ItemDataRole.UserRole + 1


class SequenceChooser(QDialog):
    """A tick box per sequence, with a search box to narrow the list.
    `checked`: positions ticked to start with (None: all). `details`: an optional second
    line per sequence (its phrases and steps), which search also looks through."""

    def __init__(
        self,
        parent,
        title: str,
        text: str,
        names: list[str],
        ok_text: str,
        checked: set[int] | None = None,
        details: list[str] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(500, 540)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 14)
        lay.setSpacing(10)
        lay.addWidget(label(title, "title"))
        lay.addWidget(label(text, "subtitle", wrap=True))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search sequences by name or phrase")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        lay.addWidget(self.search)
        self.list = QListWidget()
        self.list.setObjectName("keyList")
        for i, name in enumerate(names):
            extra = details[i] if details and i < len(details) else ""
            it = QListWidgetItem(f"{name}\n{extra}" if extra else name)
            it.setData(INDEX_ROLE, i)
            it.setData(SEARCH_ROLE, f"{name} {extra}".lower())
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            on = checked is None or i in checked
            it.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
            self.list.addItem(it)
        self.list.itemChanged.connect(lambda _it: self._update())
        self.list.itemDoubleClicked.connect(self._flip_row)
        lay.addWidget(self.list, 1)
        all_ = QPushButton("Select All")
        all_.setToolTip("Ticks every sequence the search is showing.")
        all_.clicked.connect(lambda: self._set_shown(True))
        none = QPushButton("Select None")
        none.setToolTip("Unticks every sequence the search is showing.")
        none.clicked.connect(lambda: self._set_shown(False))
        self.count = label("", "muted")
        lay.addLayout(row(all_, none, self.count, spacing=8))
        buttons = QDialogButtonBox()
        self.ok = buttons.addButton(ok_text, QDialogButtonBox.ButtonRole.AcceptRole)
        self.ok.setObjectName("primary")
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        self._update()

    def _flip_row(self, it: QListWidgetItem) -> None:
        """Double-clicking a row ticks or unticks it, as well as the tick box itself."""
        on = it.checkState() == Qt.CheckState.Checked
        it.setCheckState(Qt.CheckState.Unchecked if on else Qt.CheckState.Checked)

    def _filter(self, text: str) -> None:
        words = text.lower().split()
        for i in range(self.list.count()):
            it = self.list.item(i)
            hay = it.data(SEARCH_ROLE)
            it.setHidden(not all(w in hay for w in words))
        self._update()

    def _set_shown(self, on: bool) -> None:
        state = Qt.CheckState.Checked if on else Qt.CheckState.Unchecked
        for i in range(self.list.count()):
            it = self.list.item(i)
            if not it.isHidden():
                it.setCheckState(state)

    def chosen(self) -> list[int]:
        """Positions of the ticked sequences, hidden by the search or not."""
        return [
            self.list.item(i).data(INDEX_ROLE)
            for i in range(self.list.count())
            if self.list.item(i).checkState() == Qt.CheckState.Checked
        ]

    def _update(self) -> None:
        n = len(self.chosen())
        shown = sum(not self.list.item(i).isHidden() for i in range(self.list.count()))
        total = self.list.count()
        text = f"{n} of {total} picked"
        if shown < total:
            text += f" · showing {shown}"
        self.count.setText(text)
        self.ok.setEnabled(n > 0)

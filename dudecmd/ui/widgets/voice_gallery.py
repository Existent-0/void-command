"""Picking the voice that answers: every voice as a tile you can see at once, with what it
sounds like and a play button to hear it, instead of a long dropdown of names.

Tiles are grouped into characters, tones and the voices you made, and flow into as many
columns as fit the page, so nothing scrolls inside it. Compact tiles (the setup wizard)
show just the name, with the description as a tooltip.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QHBoxLayout,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from dudecmd.ui.widgets.common import label
from dudecmd.ui.widgets.rows import set_icon

TILE_MIN_W = 180  # narrowest a tile gets before the grid drops a column
COMPACT_MIN_W = 150
GAP = 8
GROUPS = (("voices", "Characters"), ("tones", "Tones"), ("yours", "Your Voices"))


def group_of(pack, is_custom: Callable) -> str:
    """Your own voices, sound-only packs (no words to caption), or characters."""
    if is_custom(pack):
        return "yours"
    return "voices" if pack.captions else "tones"


class VoiceTile(QPushButton):
    """One voice: its name and description, picked by clicking anywhere on it."""

    play = Signal(str)

    def __init__(self, name: str, description: str, compact: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.name = name
        self.min_w = COMPACT_MIN_W if compact else TILE_MIN_W
        self.setObjectName("voiceTile")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(11, 8, 7, 9)
        lay.setSpacing(8)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.title = label(name, "modeTitle")
        self.text = label(description, "modeText", wrap=True)
        self.text.setVisible(not compact)
        if compact:  # one line: the same height everywhere
            self.setToolTip(description)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        for w in (self.title, self.text):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            col.addWidget(w)
        col.addStretch(1)
        lay.addLayout(col, 1)
        self.listen = QToolButton()
        self.listen.setObjectName("tilePlay")
        set_icon(self.listen, "play")
        self.listen.setIconSize(QSize(12, 12))
        self.listen.setFixedSize(26, 26)
        self.listen.setCursor(Qt.CursorShape.PointingHandCursor)
        self.listen.setToolTip(f"Hear {name}")
        self.listen.setAccessibleName(f"Hear {name}")
        self.listen.clicked.connect(lambda: self.play.emit(self.name))
        lay.addWidget(
            self.listen, 0, Qt.AlignmentFlag.AlignVCenter if compact else Qt.AlignmentFlag.AlignTop
        )
        self.setAccessibleName(name)
        self.setAccessibleDescription(description)
        self.toggled.connect(self._restyle)

    def _restyle(self, _on: bool) -> None:
        self.text.style().unpolish(self.text)  # the description brightens when picked
        self.text.style().polish(self.text)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return self.layout().hasHeightForWidth()  # only while the description shows

    def heightForWidth(self, w: int) -> int:  # noqa: N802
        lay = self.layout()
        h = lay.totalHeightForWidth(w) if lay.hasHeightForWidth() else -1
        return h if h > 0 else lay.totalSizeHint().height()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.min_w, self.heightForWidth(self.min_w))

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.min_w // 2, self.heightForWidth(self.min_w))


class VoiceGallery(QWidget):
    changed = Signal(str)  # the picked voice's name
    play = Signal(str)  # the play button on a tile: hear that voice

    def __init__(self, compact: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.compact = compact
        self._min_w = COMPACT_MIN_W if compact else TILE_MIN_W
        self._max_cols = 4 if compact else 3
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(6)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._group.buttonToggled.connect(self._toggled)
        self.tiles: dict[str, VoiceTile] = {}
        self._sections: list[tuple[QWidget, QGridLayout, list[VoiceTile]]] = []
        self._cols = 0

    def set_voices(self, packs: list, is_custom: Callable) -> None:
        """Show these voices (VoicePack), keeping the picked one if it's still there."""
        keep = self.current()
        while self._lay.count():
            item = self._lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for tile in self.tiles.values():
            self._group.removeButton(tile)
        self.tiles.clear()
        self._sections.clear()
        grouped: dict[str, list] = {key: [] for key, _ in GROUPS}
        for pk in packs:
            grouped[group_of(pk, is_custom)].append(pk)
        for key, title in GROUPS:
            if not grouped[key]:
                continue
            heading = label(title, "galleryHeading")
            self._lay.addWidget(heading)
            holder = QWidget()
            grid = QGridLayout(holder)
            grid.setContentsMargins(0, 0, 0, 6)
            grid.setSpacing(GAP)
            tiles = []
            for pk in grouped[key]:
                tile = VoiceTile(pk.name, pk.description or "A voice of your own.", self.compact)
                tile.play.connect(self.play)
                self._group.addButton(tile)
                self.tiles[pk.name] = tile
                tiles.append(tile)
            self._lay.addWidget(holder)
            self._sections.append((heading, grid, tiles))
        self._cols = 0
        self._flow()
        if keep in self.tiles:
            self.set_current(keep, quiet=True)

    def current(self) -> str | None:
        tile = self._group.checkedButton()
        return tile.name if isinstance(tile, VoiceTile) else None

    def set_current(self, name: str | None, quiet: bool = False) -> None:
        tile = self.tiles.get(name or "")
        if tile is None:
            tile = next(iter(self.tiles.values()), None)
        if tile is None:
            return
        self._group.blockSignals(quiet)
        tile.setChecked(True)
        self._group.blockSignals(False)

    def _toggled(self, tile, on: bool) -> None:
        if on:
            self.changed.emit(tile.name)

    # -- as many columns as fit --
    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._flow()

    def _columns(self) -> int:
        w = self.width() or self._min_w * self._max_cols
        return max(1, min(self._max_cols, (w + GAP) // (self._min_w + GAP)))

    def _flow(self) -> None:
        cols = self._columns()
        if cols == self._cols:
            return
        self._cols = cols
        for _heading, grid, tiles in self._sections:
            for tile in tiles:
                grid.removeWidget(tile)
            for i, tile in enumerate(tiles):
                grid.addWidget(tile, i // cols, i % cols)
            for c in range(self._max_cols):
                grid.setColumnStretch(c, 1 if c < cols else 0)

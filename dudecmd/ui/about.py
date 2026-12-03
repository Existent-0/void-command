"""About: version, credits, the non-affiliation notice, and the third-party notices."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QPushButton, QVBoxLayout

from dudecmd import __version__
from dudecmd.ui.widgets.common import label, row
from dudecmd.update import REPO

DISCLAIMER = (
    "Void Command is an unofficial fan-made tool. It is not affiliated with, endorsed by or "
    "connected to Cloud Imperium Games or Roberts Space Industries. Star Citizen®, "
    "Roberts Space Industries® and Cloud Imperium® are trademarks of Cloud Imperium "
    "Rights LLC."
)


def install_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parents[2]


class AboutDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("About Void Command")
        self.resize(520, 360)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 14)
        lay.setSpacing(10)
        lay.addWidget(label("Void Command", "title"))
        lay.addWidget(label(f"Version {__version__}  ·  Created by Existent_0", "subtitle"))
        lay.addWidget(
            label("Push-to-talk voice commands for Star Citizen. Works offline.", wrap=True)
        )
        lay.addWidget(label(DISCLAIMER, "muted", wrap=True))
        lay.addWidget(
            label(
                "Built with faster-whisper, CTranslate2, the Whisper models, Qt (PySide6), "
                "RapidFuzz, PortAudio, SDL2 and other open-source parts. Their licenses are "
                "in the third-party notices.",
                "muted",
                wrap=True,
            )
        )
        notices = QPushButton("Third-Party Notices")
        notices.clicked.connect(self._notices)
        site = QPushButton("Project Page")
        site.clicked.connect(self._site)
        lay.addLayout(row(notices, site))
        lay.addStretch(1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def _notices(self) -> None:
        path = install_dir() / "THIRD_PARTY_NOTICES.txt"
        if path.exists():
            os.startfile(str(path))  # noqa: S606
        else:
            self._site()

    def _site(self) -> None:
        import webbrowser

        webbrowser.open(f"https://github.com/{REPO}")

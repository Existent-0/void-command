"""Stick Setup Guide (spec B9): Joystick Gremlin, vJoy and HidHide, one step per page.

Each page says what to do, how to tell it worked, and the most common mistake there.
Where Void Command can see the result (vJoy devices and their axes, Gremlin running, a
press arriving through vJoy), the page checks it, and Next waits for that; Skip is there
for setups it can't see. Windows only: the three tools are Windows tools.

Only reads: nothing here installs, starts or changes anything.
"""

from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QPushButton

from dudecmd.binds import stick_check as SC
from dudecmd.binds.devices import sdl_ids
from dudecmd.ui.widgets.builder import BuilderPage, BuilderShell
from dudecmd.ui.widgets.common import label

VJOY_URL = "https://github.com/BrunnerInnovation/vJoy/releases"
GREMLIN_URL = "https://whitemagic.github.io/JoystickGremlin/download"
HIDHIDE_URL = "https://github.com/nefarius/HidHide/releases"

DOUBLING = (
    "Star Citizen can't use a stick button as a modifier, so a stick only does as much "
    "as it has buttons. Three free Windows tools fix that: hold one button, and every "
    "other button does something else while you hold it."
)


class _Step(BuilderPage):
    optional = True  # Skip, for setups Void Command can't see

    def __init__(self, guide: StickSetupGuide, title: str, subtitle: str, *,
                 do: str, worked: str, mistake: str, link: tuple[str, str] | None = None,
                 checks: bool = True) -> None:  # fmt: skip
        super().__init__(title, subtitle)
        self.guide = guide
        self.checks = checks
        self.body.addWidget(label("Do this", "cardSection"))
        self.body.addWidget(label(do, wrap=True))
        if link:
            row = QHBoxLayout()
            b = QPushButton(link[0])
            b.clicked.connect(lambda _=False, u=link[1]: QDesktopServices.openUrl(QUrl(u)))
            row.addWidget(b)
            row.addStretch(1)
            self.body.addLayout(row)
        self.body.addWidget(label("It worked when", "cardSection"))
        self.body.addWidget(label(worked, wrap=True))
        self.body.addWidget(label("Most common mistake", "cardSection"))
        self.body.addWidget(label(mistake, "muted", wrap=True))
        self.status = label("", "muted", wrap=True)
        self.ok = not checks
        if checks:
            row = QHBoxLayout()
            again = QPushButton("Check Again")
            again.clicked.connect(self.check)
            row.addWidget(self.status, 1)
            row.addWidget(again)
            self.body.addLayout(row)
        self.body.addStretch(1)

    def entering(self) -> None:
        if self.checks:
            self.check()

    def check(self) -> None:
        ok, text = self.test()
        self.ok = ok
        self.status.setText(("✓ " if ok else "") + text)
        self.status.setObjectName("okText" if ok else "warnText")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.changed.emit()

    def test(self) -> tuple[bool, str]:
        return True, ""

    def complete(self) -> bool:
        return self.ok


class VJoyStep(_Step):
    def __init__(self, guide: StickSetupGuide) -> None:
        n = guide.sticks
        super().__init__(
            guide,
            "Install vJoy",
            "vJoy makes virtual sticks. Gremlin sends everything to them, and Star Citizen "
            "binds to those instead of your real sticks.",
            do=(
                "Install the signed vJoy from Brunner Innovation (not the old SourceForge "
                f"one). Then open Configure vJoy and turn on {_many(n, 'device')}, each "
                "with every axis and at least 64 buttons."
            ),
            worked=f"Void Command sees {_many(n, 'vJoy device')}, each with axes.",
            mistake="Leaving the axes off: the device shows up, but nothing can steer.",
            link=("Open vJoy's Download Page", VJOY_URL),
        )

    def test(self) -> tuple[bool, str]:
        vjoy = [s for s in self.guide.seen() if SC.is_vjoy(s.name, sdl_ids(s.guid))]
        if not vjoy:
            return False, "No vJoy device yet."
        if any(s.axes == 0 for s in vjoy):
            return False, "A vJoy device has no axes. Turn them on in Configure vJoy."
        if len(vjoy) < self.guide.sticks:
            return False, f"Only {_many(len(vjoy), 'vJoy device')} so far."
        return True, f"{_many(len(vjoy), 'vJoy device')}, with axes."


class GremlinStep(_Step):
    def __init__(self, guide: StickSetupGuide) -> None:
        super().__init__(
            guide,
            "Install Joystick Gremlin",
            "Gremlin reads your real sticks and decides what each button does.",
            do=(
                "Install Joystick Gremlin and start it. Make two modes: Base, and Modifier, "
                "held on one button you like. One rule keeps binds easy to read in game: a "
                "button sends its own number, plus 30 while Modifier is held (button 11 "
                "becomes 41). Send everything to your vJoy devices."
            ),
            worked="Gremlin is running.",
            mistake=(
                "Gremlin's profile turned off. It only sends to vJoy while the profile is "
                "on (the button at the top left)."
            ),
            link=("Open Gremlin's Download Page", GREMLIN_URL),
        )

    def test(self) -> tuple[bool, str]:
        from dudecmd import system

        if system.gremlin_running():
            return True, "Gremlin is running."
        return False, "Gremlin isn't running yet."


class HidHideStep(_Step):
    def __init__(self, guide: StickSetupGuide) -> None:
        super().__init__(
            guide,
            "Install HidHide",
            "HidHide hides your real sticks from Star Citizen, so the game only sees the "
            "vJoy ones and never gets the same press twice.",
            do=(
                "Install HidHide and restart Windows. In HidHide, add Joystick Gremlin to "
                "the allowed apps, then tick your real sticks and pedals to hide them. "
                "Leave the vJoy devices alone. Then unplug the sticks and plug them back "
                "in: HidHide only hides a device when Windows next finds it."
            ),
            worked="Void Command sees the vJoy devices, and not your real sticks.",
            mistake=(
                "Adding Star Citizen to the allowed apps. That lets the game see the real "
                "sticks again, so every press counts twice."
            ),
            link=("Open HidHide's Download Page", HIDHIDE_URL),
        )

    def test(self) -> tuple[bool, str]:
        real = [s for s in self.guide.seen() if not SC.is_vjoy(s.name, sdl_ids(s.guid))]
        if real:
            names = " and ".join(sorted({s.name for s in real}))
            return False, f"Still visible: {names}. Hide it, then unplug and replug it."
        return True, "Only the vJoy devices are visible."


class PressStep(_Step):
    """Confirm by input (DESIGN.md §11): press a real button, and it should come
    through vJoy."""

    def __init__(self, guide: StickSetupGuide) -> None:
        super().__init__(
            guide,
            "Try It",
            "Start Gremlin with the profile on first, then Star Citizen: the game only "
            "looks for sticks as it starts.",
            do="With Gremlin running and its profile on, press any button on your stick.",
            worked="The press comes through vJoy.",
            mistake="Starting the game before Gremlin. Close the game, start Gremlin, then "
            "the game again.",
        )
        from dudecmd.ui.widgets.stick_listen import StickListener

        self.listener = StickListener(self, hub=guide.hub)
        self.listener.pressed.connect(self._heard)
        self.heard = ""

    def entering(self) -> None:
        if self.listener.error():
            self.ok = False
            self.status.setText("Void Command can't read sticks here. Skip this step.")
            return
        self.listener.start()
        self.check()

    def left(self) -> None:
        self.listener.stop()

    def _heard(self, stick, token: str) -> None:
        vjoy = SC.is_vjoy(stick.name, sdl_ids(stick.guid))
        self.heard = stick.name if vjoy else "!" + stick.name
        self.check()

    def test(self) -> tuple[bool, str]:
        if not self.heard:
            return False, "Waiting for a press."
        if self.heard.startswith("!"):
            return False, (
                f"That came from {self.heard[1:]} itself, not vJoy. Hide it with HidHide."
            )
        return True, "It came through vJoy."


class SwapStep(_Step):
    def __init__(self, guide: StickSetupGuide) -> None:
        super().__init__(
            guide,
            "If the Sticks Come Up Swapped",
            "Windows decides the order, so your left stick can land on the game's second stick.",
            do=(
                "In game, open Keybindings and bind something to a button on your left "
                "stick. If it shows as Joystick 2, open the console with the ~ key and "
                "type: pp_resortdevices joystick 1 2"
            ),
            worked="Your left stick shows as Joystick 1.",
            mistake=(
                "Swapping js1 and js2 inside a layout file instead. It works until the "
                "next update, then the binds land on the wrong stick."
            ),
            checks=False,
        )


class DoneStep(_Step):
    apply_text = "Done"

    def __init__(self, guide: StickSetupGuide) -> None:
        super().__init__(
            guide,
            "Ready to Bind",
            "Bind in game, or let the Keybind Builder do it: it hears your presses through "
            "vJoy, as the game does.",
            do=(
                "Bind with Modifier held for the second job of each button. In game it "
                "shows as the higher number (button 41)."
            ),
            worked="Holding Modifier makes a button do its other job in game.",
            mistake="Binding the Modifier button itself to something in game.",
            checks=False,
        )


def _many(n: int, word: str) -> str:
    return f"{n} {word}{'s' if n != 1 else ''}"


class StickSetupGuide(BuilderShell):
    def __init__(self, sticks: int = 2, parent=None, hub=None) -> None:
        super().__init__("Stick Setup Guide", parent)
        self.sticks = max(1, sticks)
        self.hub = hub
        self.set_pages(
            [
                VJoyStep(self),
                GremlinStep(self),
                HidHideStep(self),
                PressStep(self),
                SwapStep(self),
                DoneStep(self),
            ]
        )
        self.go(0)

    def has_answers(self) -> bool:
        return False  # nothing to lose: closing never asks

    def seen(self) -> list[SC.SeenStick]:
        hub = self.hub
        if hub is None:
            from dudecmd.triggers.joystick import JoystickHub

            hub = JoystickHub.shared()
            hub.ensure_started()
        return [SC.SeenStick(g, n, a) for g, _o, n, a in hub.table.with_axes(pads=False)]


def show_stick_guide(parent, sticks: int = 2) -> None:
    from dudecmd import system

    if not system.IS_WINDOWS:
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.information(
            parent,
            "Windows Only",
            "Joystick Gremlin, vJoy and HidHide are Windows tools, so the Stick Setup "
            "Guide is only on Windows.",
        )
        return
    StickSetupGuide(sticks, parent).exec()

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


class StarterStep(_Step):
    """B10: a Gremlin profile for the player's own sticks, made by pressing (confirm by
    input): a button on each stick, then the one they want as Modifier. Comes before
    HidHide, while Void Command can still see the real sticks."""

    def __init__(self, guide: StickSetupGuide) -> None:
        super().__init__(
            guide,
            "Make a Starter Profile",
            "Void Command can write a Gremlin profile for your sticks: every button and "
            "axis sent to vJoy, and a Modifier that gives each button a second job.",
            do="Do what each line asks. Then save the profile, open it in Gremlin and turn it on.",
            worked="Gremlin shows your buttons in two modes, Base and Modifier.",
            mistake="Picking a Modifier you also need for something else. It only "
            "switches modes; it never reaches the game.",
            checks=False,
        )
        from dudecmd.ui.widgets.stick_listen import StickListener

        roles = (
            (("left", "Press any button on your left stick."),
             ("right", "Press any button on your right stick."))
            if guide.sticks > 1 else (("stick", "Press any button on your stick."),)
        )  # fmt: skip
        self.roles = (*roles, ("modifier", "Press the button you want as your Modifier."))
        self.picks: dict[str, tuple] = {}  # role -> (GremlinDevice, SdlStick, token)
        self.lines: dict[str, object] = {}
        at = 2  # right under "Do this"
        for i, (role, ask) in enumerate(self.roles):
            line = label(ask, "muted", wrap=True)
            self.body.insertWidget(at + i, line)
            self.lines[role] = line
        row = QHBoxLayout()
        self.again = QPushButton("Start Over")
        self.again.clicked.connect(self._again)
        self.save = QPushButton("Save Profile")
        self.save.clicked.connect(self._save)
        row.addWidget(self.save)
        row.addWidget(self.again)
        row.addStretch(1)
        self.body.insertLayout(at + len(self.roles), row)
        self.note = label(
            "Buttons past 30 aren't in it (some sticks report far more than they have). "
            "Add any you need in Gremlin.",
            "muted",
            wrap=True,
        )
        self.body.insertWidget(at + len(self.roles) + 1, self.note)
        self.body.insertWidget(at + len(self.roles) + 2, self.status)  # saved, or what's wrong
        self.listener = StickListener(self, hub=guide.hub)
        self.listener.pressed.connect(self._heard)
        self.devices: list = []

    def entering(self) -> None:
        from dudecmd.binds import gremlin as GR

        self.devices = GR.devices_from_log(self.guide.gremlin_log())
        if not self.devices:
            self.status.setText(
                "Gremlin hasn't seen your sticks yet. Start it once with them plugged in, "
                "then come back to this step."
            )
        if not self.listener.error() and self.devices:
            self.listener.start()
        self._show()

    def left(self) -> None:
        self.listener.stop()

    def _next(self) -> str | None:
        return next((r for r, _a in self.roles if r not in self.picks), None)

    def _show(self, role: str | None = None, warn: str = "") -> None:
        now = self._next()
        for r, ask in self.roles:
            line = self.lines[r]
            if r == role and warn:
                text, name = warn, "warnText"
            elif r in self.picks:
                dev, _s, token = self.picks[r]
                what = token.replace("button", "Button ") if r == "modifier" else dev.name
                what = " ".join(what.split())  # Gremlin pads names with spaces
                text, name = f"✓ Heard: {what}", "okText"
            elif r == now and self.devices:
                text, name = ask, "accentText"
            else:
                text, name = ask, "muted"
            line.setText(text)
            line.setObjectName(name)
            line.style().unpolish(line)
            line.style().polish(line)
        self.save.setEnabled(now is None)

    def _heard(self, stick, token: str) -> None:
        from dudecmd.binds import gremlin as GR

        role = self._next()
        if role is None:
            return
        if SC.is_vjoy(stick.name, sdl_ids(stick.guid)):
            self._show(role, "That's a vJoy device. Press a button on the real stick.")
            return
        same = [d for d in self.devices if GR.same_name(d.name, stick.name)]
        if not same:
            self._show(role, f"Gremlin hasn't seen {stick.name}. Start it with the stick "
                             "plugged in, then Start Over.")  # fmt: skip
            return
        dev = same[min(stick.occurrence, len(same)) - 1]
        if role == "modifier":
            n = token[6:] if token.startswith("button") else ""
            sticks = [p[0] for r, p in self.picks.items() if r != "modifier"]
            if not n.isdigit() or dev not in sticks:
                self._show(role, "Press a button (not a hat) on one of your sticks.")
                return
            if int(n) > 30:
                self._show(role, "Pick a button numbered 30 or lower.")
                return
        elif any(p[0] == dev for p in self.picks.values()):
            self._show(role, "That's the same stick. Use the other one.")
            return
        self.picks[role] = (dev, stick, token)
        if self._next() is None:
            self.listener.stop()
        self._show()

    def _again(self) -> None:
        self.picks.clear()
        if not self.listener.error() and self.devices:
            self.listener.start()
        self._show()

    def plans(self) -> tuple[list, tuple[str, int]]:
        from dudecmd.binds import gremlin as GR

        hub = self.guide.table()
        plans, axes_used = [], {}
        for vjoy, (role, _ask) in enumerate(r for r in self.roles if r[0] != "modifier"):
            dev, stick, _t = self.picks[role]
            axes, buttons, hats = hub.size(stick.guid, stick.occurrence)
            plans.append(GR.Plan(dev, vjoy + 1, max(buttons, 0), max(axes, 0), max(hats, 0)))
            axes_used[vjoy + 1] = max(axes, 0)
        # Pedals and other axis-only devices: their axes go on the vJoy devices' free ones.
        picked = {p.device.guid for p in plans}
        for g, occ, name, axes in hub.with_axes(pads=False):
            _a, buttons, _h = hub.size(g, occ)
            same = [d for d in self.devices if GR.same_name(d.name, name)]
            if buttons == 0 and axes > 0 and same and same[0].guid not in picked:
                plans += GR.place_axes(same[0], axes, axes_used)
        dev, _s, token = self.picks["modifier"]
        return plans, (dev.guid, int(token[6:]))

    def _save(self) -> None:
        from pathlib import Path

        from PySide6.QtWidgets import QFileDialog

        from dudecmd import system
        from dudecmd.binds import gremlin as GR

        plans, modifier = self.plans()
        folder = system.documents_dir() or Path.home()
        path, _f = QFileDialog.getSaveFileName(
            self, "Save the Gremlin Profile", str(Path(folder) / "Void Command starter.xml"),
            "Gremlin profile (*.xml)",
        )  # fmt: skip
        if not path:
            return
        self.write(path, GR.starter_profile(plans, modifier))

    def write(self, path: str, text: str) -> None:
        from pathlib import Path

        try:
            Path(path).write_text(text, encoding="utf-8")
        except OSError as exc:
            self.status.setText(f"Couldn't save it: {exc}")
            self.status.setObjectName("warnText")
        else:
            self.status.setText(f"✓ Saved {Path(path).name}. Open it in Gremlin and turn it on.")
            self.status.setObjectName("okText")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)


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
        if guide.service is not None:
            at = self.body.count() - 1
            self.body.insertWidget(
                at,
                label(
                    "The game comes with its own stick binds, which can fight the new ones. "
                    "This layout file clears them; load it in Star Citizen's keybinding "
                    "options.",
                    "muted",
                    wrap=True,
                ),
            )
            row = QHBoxLayout()
            clear = QPushButton("Save a Layout Without Stick Binds")
            clear.clicked.connect(self._clear)
            row.addWidget(clear)
            row.addStretch(1)
            self.body.insertLayout(at + 1, row)
            self.saved = label("", "okText", wrap=True)
            self.body.insertWidget(at + 2, self.saved)

    def _clear(self) -> None:
        from dudecmd.binds import builder as B
        from dudecmd.binds.session import LAYOUT
        from dudecmd.ui.suggest_dialog import session_for

        try:
            session = session_for(self.guide.service)
        except Exception as exc:  # the game folder can't be read
            self.saved.setText(f"Couldn't read your keybinds: {exc}")
            return
        if session is None:
            self.saved.setText("Pick your game folder in Settings first.")
            return
        changes = B.clear_stick_defaults(session)
        out = session.apply(changes, LAYOUT, "Clear the game's stick binds",
                            layout_name="void_command_no_sticks")  # fmt: skip
        self.saved.setText(
            f"✓ Saved {out.layout.name if out.layout else 'the layout'} "
            f"({len(changes)} stick binds cleared). Load it in Star Citizen's keybinding "
            "options."
        )


def _many(n: int, word: str) -> str:
    return f"{n} {word}{'s' if n != 1 else ''}"


class StickSetupGuide(BuilderShell):
    def __init__(self, sticks: int = 2, parent=None, hub=None, service=None) -> None:
        super().__init__("Stick Setup Guide", parent)
        self.sticks = max(1, sticks)
        self.hub = hub
        self.service = service  # with it, the last step can save a layout file
        self.set_pages(
            [
                VJoyStep(self),
                GremlinStep(self),
                StarterStep(self),
                HidHideStep(self),
                PressStep(self),
                SwapStep(self),
                DoneStep(self),
            ]
        )
        self.go(0)

    def has_answers(self) -> bool:
        return False  # nothing to lose: closing never asks

    def table(self):
        hub = self.hub
        if hub is None:
            from dudecmd.triggers.joystick import JoystickHub

            hub = JoystickHub.shared()
            hub.ensure_started()
        return hub.table

    def seen(self) -> list[SC.SeenStick]:
        return [SC.SeenStick(g, n, a) for g, _o, n, a in self.table().with_axes(pads=False)]

    def gremlin_log(self) -> str:
        """Gremlin's system.log, read only, for the devices it has seen."""
        from dudecmd import system

        folder = system.gremlin_folder()
        try:
            return (folder / "system.log").read_text(encoding="utf-8", errors="replace")
        except (OSError, TypeError):
            return ""


def show_stick_guide(parent, sticks: int = 2, service=None) -> None:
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
    StickSetupGuide(sticks, parent, service=service).exec()

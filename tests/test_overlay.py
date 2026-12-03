"""On-screen overlay: what it shows, click-through, arranging and resizing."""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from test_ui import qapp, service  # noqa: F401
from test_voice import index  # noqa: F401

from dudecmd.pipeline import LogEntry
from dudecmd.ui.overlay import FAIL, MIN_H, MIN_W, MISS, OK, Overlay, describe, resize_rect


def _e(heard, *, ok=False, accepted=False, kind="execute", outcome="", dry=False):
    return LogEntry(
        "12:00:00",
        heard,
        "Landing Gear",
        95.0,
        "-",
        300.0,
        outcome,
        kind=kind,
        ok=ok,
        accepted=accepted,
        dry=dry,
    )


def test_results_are_described():
    assert describe(_e("landing gear", ok=True, accepted=True)) == (OK, "Ran")
    assert describe(_e("landing gear", ok=True, accepted=True, dry=True))[0] == OK
    assert describe(_e("mumble", kind="reject")) == (MISS, "Didn't catch that")
    assert describe(_e("", kind="reject")) == (MISS, "No words heard")
    assert describe(_e("lights", accepted=True, kind="unavailable"))[0] == FAIL
    # Open Mic noise never pops the overlay up.
    assert describe(_e("chatter", kind="reject", outcome="Open Mic: reject")) is None


def test_resizing_from_every_side_keeps_a_minimum():
    g = QRect(100, 100, 400, 100)
    assert resize_rect(g, "", 10, 20) == QRect(110, 120, 400, 100)
    assert resize_rect(g, "r", 50, 0).width() == 450
    assert resize_rect(g, "l", 50, 0).left() == 150
    assert resize_rect(g, "b", 0, 30).height() == 130
    tl = resize_rect(g, "tl", -20, -10)
    assert (tl.left(), tl.top(), tl.right(), tl.bottom()) == (80, 90, g.right(), g.bottom())
    tiny = resize_rect(g, "br", -1000, -1000)
    assert tiny.width() == MIN_W and tiny.height() == MIN_H


def test_overlay_shows_listening_then_result_and_stays_click_through(service, qapp):  # noqa: F811
    service.config["overlay"]["enabled"] = True
    o = Overlay(service)
    assert o.windowFlags() & Qt.WindowType.WindowTransparentForInput
    assert o.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
    o.set_state("Listening")
    assert o.isVisible() and o.status == "listening"
    o.show_entry(_e("landing gear", ok=True, accepted=True))
    assert o.status == OK and o.heard == "landing gear" and o.linger.isActive()
    o.grab()  # paints without errors
    o._hide_now()
    assert not o.isVisible()
    # Off: nothing shows.
    service.config["overlay"]["enabled"] = False
    o.set_state("Listening")
    assert not o.isVisible()
    o.close()


def test_arranging_takes_the_mouse_and_saves_the_box(service, qapp):  # noqa: F811
    service.config["overlay"]["enabled"] = True
    saved = []
    o = Overlay(service, save=lambda: saved.append(True))
    o.arrange()
    assert o.arranging and not (o.windowFlags() & Qt.WindowType.WindowTransparentForInput)
    assert o.bar is not None and o.bar.isVisible()
    o.bar.size.setValue(22)
    assert service.config["overlay"]["font_size"] == 22
    o.setGeometry(QRect(200, 150, 500, 140))
    o.grab()
    o.end_arrange()
    assert service.config["overlay"]["geometry"] == [200, 150, 500, 140]
    assert saved and not o.arranging and not o.isVisible()
    assert o.windowFlags() & Qt.WindowType.WindowTransparentForInput
    o.bar.close()
    o.close()

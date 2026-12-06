"""Accessibility: how the app looks and behaves for people who need it to be easier to see,
hear, reach or read. Settings › Accessibility; everything here reads config["access"].

Interface scale needs a restart (Qt reads it before the first window). Everything else
applies straight away.
"""

from __future__ import annotations

import dataclasses
import logging
import os
import re

log = logging.getLogger(__name__)

SCALES = (100, 125, 150, 175, 200)
TEXT_SIZES = {"normal": 1.0, "large": 1.15, "larger": 1.3}
TOOLTIP_DELAYS = {"quick": 300, "normal": 700, "slow": 1600}
TOOLTIP_STAY_MS = 60_000

# Plain black, white and bright colours with strong contrast against each other.
HIGH_CONTRAST = {
    "background": "#000000",
    "surface": "#0A0A0A",
    "raised": "#161616",
    "border": "#CFCFCF",
    "accent": "#7E4AEE",  # white on it reads at 5:1 (primary buttons)
    "accent_deep": "#5B2DB8",
    "accent_light": "#E0D0FF",
    "text": "#FFFFFF",
    "muted": "#E6E6E6",
    "success": "#4CF0A8",
    "warning": "#FFD050",
    "error": "#FF7080",
}

SYMBOLS = {"ok": "✓", "miss": "⚠", "fail": "✕"}


def access(config: dict) -> dict:
    return config.get("access") or {}


# -- what the system says (Windows settings, or the Linux desktop's) --------------------------


def system_high_contrast() -> bool:
    from dudecmd import system

    return system.high_contrast_on()


def system_animations_on() -> bool:
    from dudecmd import system

    return system.animations_on()


def _auto(value, windows) -> bool:
    if value == "auto" or value is None:
        return windows()
    return value in (True, "on")


def high_contrast(config: dict) -> bool:
    return _auto(access(config).get("high_contrast", "auto"), system_high_contrast)


def reduce_motion(config: dict) -> bool:
    return _auto(access(config).get("reduce_motion", "auto"), lambda: not system_animations_on())


def captions_on(config: dict) -> bool:
    a = access(config)
    return bool(a.get("captions") or a.get("visual_only"))


def symbols_on(config: dict) -> bool:
    return bool(access(config).get("status_symbols"))


def simple_mode(config: dict) -> bool:
    return bool(access(config).get("simple_mode"))


def with_symbol(status: str, text: str, config: dict) -> str:
    """ "Ran" becomes "✓ Ran" when status symbols are on, so colour isn't the only clue."""
    sym = SYMBOLS.get(status)
    return f"{sym} {text}" if sym and symbols_on(config) else text


# -- interface scale (before the QApplication exists) --------------------------------------------


def apply_scale_env(config: dict) -> None:
    scale = int(access(config).get("scale", 100) or 100)
    if scale != 100 and "QT_SCALE_FACTOR" not in os.environ:
        os.environ["QT_SCALE_FACTOR"] = f"{scale / 100:g}"


# -- the stylesheet --------------------------------------------------------------------------------

_PT = re.compile(r"(font-size:\s*)(\d+(?:\.\d+)?)(pt|px)")

EXTRA_BIG_TARGETS = """
QPushButton, QToolButton { min-height: 34px; padding: 8px 16px; }
QCheckBox::indicator, QRadioButton::indicator, QListWidget::indicator,
QTreeWidget::indicator { width: 22px; height: 22px; }
QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox { min-height: 32px; }
QTreeWidget::item, QListWidget::item { padding: 7px 4px; }
QScrollBar:vertical { width: 16px; }
QScrollBar:horizontal { height: 16px; }
QSlider::handle:horizontal { width: 22px; margin: -8px 0; }
"""

EXTRA_FOCUS = """
*:focus { outline: none; }
QCheckBox, QRadioButton { border: 2px solid transparent; padding-right: 6px; }
QPushButton:focus, QToolButton:focus, QCheckBox:focus, QRadioButton:focus,
QComboBox:focus, QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QSlider:focus,
QListWidget:focus, QTreeWidget:focus, QTableWidget:focus, QTextBrowser:focus {
    border: 2px solid {focus}; }
"""

EXTRA_HIGH_CONTRAST = """
QPushButton, QToolButton, QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox,
QListWidget, QTreeWidget, QTextBrowser, QFrame#card { border-width: 2px; }
QLabel#muted, QLabel#subtitle, QLabel#statCaption { color: {text}; }
"""


def theme_for(theme, config: dict):
    """The theme with the high contrast colours swapped in, if that's on."""
    if theme is None or not high_contrast(config):
        return theme
    return dataclasses.replace(theme, palette={**theme.palette, **HIGH_CONTRAST})


def stylesheet(theme, config: dict) -> str:
    """The theme's stylesheet with text size, high contrast, big targets and focus outlines."""
    t = theme_for(theme, config)
    qss = t.stylesheet()
    a = access(config)
    factor = TEXT_SIZES.get(a.get("text_size", "normal"), 1.0)
    if factor != 1.0:
        qss = _PT.sub(lambda m: f"{m.group(1)}{float(m.group(2)) * factor:g}{m.group(3)}", qss)
    extra = ""
    if high_contrast(config):
        extra += EXTRA_HIGH_CONTRAST
    if a.get("big_targets"):
        extra += EXTRA_BIG_TARGETS
    if a.get("focus_outline") or high_contrast(config):
        extra += EXTRA_FOCUS
    if extra:
        from dudecmd.ui.theme import derived_colors

        values = {
            **t.palette,
            **derived_colors(t.palette),
            "focus": t.palette.get("warning", "#FFD050"),
        }
        qss += re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), m.group(0)), extra)
    return qss


def apply_appearance(app, theme, config: dict) -> None:
    """Restyle the running app to match Settings › Accessibility."""
    from PySide6.QtGui import QFont

    from dudecmd.ui.widgets.common import FONTS, set_palette

    if theme is None:
        return
    t = theme_for(theme, config)
    install_tooltips(app, config)  # sets the style, which would reset the palette after
    from dudecmd.ui.widgets import wheel

    wheel.install(app)
    set_palette(t.palette)
    FONTS["title"] = t.title_font
    app.setPalette(qt_palette(t.palette))
    factor = TEXT_SIZES.get(access(config).get("text_size", "normal"), 1.0)
    f = QFont(app.font())
    f.setPointSizeF(t.font_size * factor)
    app.setFont(f)
    app.setStyleSheet(stylesheet(theme, config))


def qt_palette(colors: dict[str, str]):
    """The theme's colours as Qt's own palette, for everything the stylesheet doesn't
    reach: selected text (also once the box loses focus), disabled controls, and the
    parts Windows draws itself. Without it those fall back to Windows' light colours."""
    from PySide6.QtGui import QColor, QPalette

    R, G = QPalette.ColorRole, QPalette.ColorGroup
    c = {k: QColor(v) for k, v in colors.items()}
    pal = QPalette()
    roles = {
        R.Window: c["background"],
        R.WindowText: c["text"],
        R.Base: c["raised"],
        R.AlternateBase: c["surface"],
        R.Text: c["text"],
        R.Button: c["raised"],
        R.ButtonText: c["text"],
        R.BrightText: c["text"],
        R.ToolTipBase: c["raised"],
        R.ToolTipText: c["text"],
        R.PlaceholderText: c["muted"],
        R.Highlight: c["accent_deep"],  # white on it reads far better than on the accent
        R.HighlightedText: QColor("#FFFFFF"),
        R.Link: c["accent_light"],
        R.LinkVisited: c["accent_light"],
        R.Light: c["border"],
        R.Midlight: c["border"],
        R.Mid: c["border"],
        R.Dark: c["background"],
        R.Shadow: c["background"],
    }
    if hasattr(R, "Accent"):  # Qt 6.6+: the Windows 11 style draws selections with it
        roles[R.Accent] = c["accent"]
    for group in (G.Active, G.Inactive, G.Disabled):
        for role, color in roles.items():
            pal.setColor(group, role, color)
    for role in (R.WindowText, R.Text, R.ButtonText):
        pal.setColor(G.Disabled, role, c["muted"])
    pal.setColor(G.Inactive, R.Highlight, c["accent_deep"])
    if hasattr(R, "Accent"):
        pal.setColor(G.Inactive, R.Accent, c["accent_deep"])
    pal.setColor(G.Disabled, R.Highlight, c["border"])
    pal.setColor(G.Disabled, R.Base, c["surface"])
    return pal


# -- tooltips --------------------------------------------------------------------------------------


def install_tooltips(app, config: dict) -> None:
    """The app's look on every system (Qt's Fusion style, so Windows 11 doesn't add its
    own spacing to lists), small uppercase table headers, and the tooltip settings:
    slower tooltips, and tooltips that stay until the mouse moves away."""
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QProxyStyle, QStyle, QStyleOptionHeader, QToolTip

    a = access(config)
    delay = TOOLTIP_DELAYS.get(a.get("tooltip_delay", "normal"), 700)
    stay = bool(a.get("tooltips_stay"))
    state = getattr(app, "_access_tooltips", None)
    if state is None:
        header_label = QStyle.ControlElement.CE_HeaderLabel

        class Style(QProxyStyle):
            # Only drawControl is overridden: every override here is a Python call from Qt,
            # and the tooltip delay goes through the app's style hints instead.
            def drawControl(self, element, option, painter, widget=None):  # noqa: N802
                if element == header_label and isinstance(option, QStyleOptionHeader):
                    option = QStyleOptionHeader(option)
                    option.text = option.text.upper()
                    f = QFont(painter.font())
                    f.setPointSizeF(max(7.0, f.pointSizeF() - 1.5))
                    f.setBold(True)
                    f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.7)
                    painter.save()
                    painter.setFont(f)
                    super().drawControl(element, option, painter, widget)
                    painter.restore()
                    return
                super().drawControl(element, option, painter, widget)

        tooltip = QEvent.Type.ToolTip

        class Filter(QObject):
            # Installed only while "tooltips stay" is on, so it costs nothing otherwise.
            def eventFilter(self, obj, event):  # noqa: N802 - Qt override
                if event.type() == tooltip:
                    text = obj.toolTip() if hasattr(obj, "toolTip") else ""
                    if text:
                        QToolTip.showText(event.globalPos(), text, obj, obj.rect(), TOOLTIP_STAY_MS)
                        return True
                return False

        style = Style("Fusion")
        app.setStyle(style)
        state = app._access_tooltips = [style, Filter(app), False]
    style, filt, installed = state
    app.styleHints().setToolTipWakeUpDelay(delay)
    if stay != installed:
        if stay:
            app.installEventFilter(filt)
        else:
            app.removeEventFilter(filt)
        state[2] = stay


# -- screen readers --------------------------------------------------------------------------------


def name_controls(root) -> int:
    """Give every control a name a screen reader can say: buttons with only a symbol get
    their tooltip as a name, and tooltips become descriptions. Returns how many it named."""
    from PySide6.QtWidgets import QAbstractButton, QWidget

    named = 0
    for w in root.findChildren(QWidget):
        tip = w.toolTip()
        if isinstance(w, QAbstractButton) and not w.accessibleName():
            text = w.text().replace("&", "").strip()
            if (not text or len(text) <= 2) and tip:
                w.setAccessibleName(_plain(tip))
                named += 1
        if tip and not w.accessibleDescription():
            w.setAccessibleDescription(_plain(tip))
    return named


def _plain(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text).strip()


def announce(widget, text: str) -> None:
    """Have a screen reader say `text` (Narrator, NVDA). Quietly does nothing on Qt versions
    without announcements."""
    try:
        from PySide6.QtGui import QAccessible, QAccessibleAnnouncementEvent

        if widget is None or not QAccessible.isActive():
            return
        QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(widget, text))
    except Exception:
        log.debug("No screen reader announcement", exc_info=True)

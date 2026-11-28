"""Vector icon assets and crisp dynamic QIcon rendering for tray and menus."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6 import QtCore, QtGui, QtWidgets

if TYPE_CHECKING:
    from headphone_switch_pkg.config import AppConfig

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

ICON_CHOICES: list[tuple[str, str]] = [
    ("auto", "Auto Detect"),
    ("headphones", "Headphones"),
    ("speakers", "Speakers"),
    ("lineout", "Line Out"),
    ("hdmi", "HDMI / DisplayPort"),
    ("bluetooth", "Bluetooth"),
    ("usb", "USB Audio"),
    ("mic", "Microphone"),
    ("virtual", "Virtual Output"),
]

SPEAKER_ICON_CHOICES: list[tuple[str, str]] = [
    ("stereo_bold", "Stereo"),
    ("studio_monitor", "Monitor"),
    ("desk_pod", "Pod"),
    ("soundbar", "Soundbar"),
    ("boombox", "Boombox"),
    ("speaker_waves", "Cone"),
    ("theme", "Theme"),
    ("custom", "Custom..."),
]

HEADPHONE_ICON_CHOICES: list[tuple[str, str]] = [
    ("classic", "Classic"),
    ("studio_cans", "Studio"),
    ("headset_mic", "Headset"),
    ("earbuds", "Earbuds"),
    ("open_back", "Open-Back"),
    ("sleek_arc", "Sleek"),
    ("theme", "Theme"),
    ("custom", "Custom..."),
]

BLUETOOTH_ICON_CHOICES: list[tuple[str, str]] = [
    ("earbuds", "Earbuds"),
    ("headset_mic", "Headset"),
    ("classic", "Over-Ear"),
    ("bt_badge", "BT Badge"),
    ("desk_pod", "Speaker"),
    ("theme", "Theme"),
    ("custom", "Custom..."),
]

USB_ICON_CHOICES: list[tuple[str, str]] = [
    ("usb_plug", "USB Audio"),
    ("headset_mic", "Headset"),
    ("classic", "Headphones"),
    ("desk_pod", "Speaker"),
    ("theme", "Theme"),
    ("custom", "Custom..."),
]

HDMI_ICON_CHOICES: list[tuple[str, str]] = [
    ("display", "Monitor"),
    ("soundbar", "Soundbar"),
    ("theme", "Theme"),
    ("custom", "Custom..."),
]


def icon_choices_for_type(icon_type: str) -> list[tuple[str, str]]:
    """Return the icon style tile choices appropriate for a given endpoint icon_type."""
    if icon_type == "headphones":
        return HEADPHONE_ICON_CHOICES
    if icon_type in ("speakers", "lineout"):
        return SPEAKER_ICON_CHOICES
    if icon_type == "bluetooth":
        return BLUETOOTH_ICON_CHOICES
    if icon_type == "usb":
        return USB_ICON_CHOICES
    if icon_type == "hdmi":
        return HDMI_ICON_CHOICES
    return SPEAKER_ICON_CHOICES


def default_style_for_type(icon_type: str, label_hint: str = "") -> tuple[str, str]:
    """Return sensible default (style_key, color_style) for an icon_type and device label."""
    hint = label_hint.lower()
    if icon_type == "headphones":
        return "classic", "blue_accent"
    if icon_type in ("speakers", "lineout"):
        return "stereo_bold", "monochrome"
    if icon_type == "bluetooth":
        if "speaker" in hint or "soundbar" in hint or "boom" in hint:
            return "desk_pod", "blue_accent"
        return "earbuds", "blue_accent"
    if icon_type == "usb":
        if "headset" in hint or "headphone" in hint:
            return "headset_mic", "blue_accent"
        return "usb_plug", "blue_accent"
    if icon_type == "hdmi":
        return "display", "blue_accent"
    return "stereo_bold", "monochrome"

TRAY_COLOR_CHOICES: list[tuple[str, str]] = [
    ("monochrome", "Panel Monochrome (Match Tray)"),
    ("blue_accent", "Cool Blue Accent"),
    ("emerald_accent", "Emerald Accent"),
]


def is_dark_theme() -> bool:
    """Return True when the active Qt palette uses light text on dark backgrounds."""
    app = QtWidgets.QApplication.instance()
    if isinstance(app, QtWidgets.QApplication):
        fg = app.palette().color(QtGui.QPalette.ColorRole.WindowText)
        return fg.lightness() > 128
    return True


def _panel_fg() -> QtGui.QColor:
    return QtGui.QColor("#e8edf5") if is_dark_theme() else QtGui.QColor("#1e293b")


def _panel_secondary() -> QtGui.QColor:
    return QtGui.QColor("#cbd5e1") if is_dark_theme() else QtGui.QColor("#475569")


def _resolve_accent(color_style: str) -> QtGui.QColor:
    if color_style == "blue_accent":
        return QtGui.QColor("#38bdf8")
    if color_style == "emerald_accent":
        return QtGui.QColor("#34d399")
    return _panel_secondary()


def _tray_colors(
    icon_type: str,
    muted: bool,
    headphones_color: str = "blue_accent",
    speakers_color: str = "monochrome",
    color_style_override: str | None = None,
) -> tuple[QtGui.QColor, QtGui.QColor]:
    """Return (primary_stroke_color, accent_color) tailored to panel theme and user choices."""
    base = _panel_fg()
    if muted:
        return QtGui.QColor("#94a3b8"), QtGui.QColor("#ef4444")

    if color_style_override:
        return base, _resolve_accent(color_style_override)
    if icon_type == "headphones":
        return base, _resolve_accent(headphones_color)
    if icon_type in ("speakers", "lineout"):
        return base, _resolve_accent(speakers_color)
    if icon_type == "bluetooth":
        return base, QtGui.QColor("#38bdf8")
    if icon_type == "hdmi":
        return base, QtGui.QColor("#a78bfa")
    if icon_type == "mic":
        return base, QtGui.QColor("#fb923c")
    return base, _panel_secondary()


# ---- Headphone Icon Painters ----


def _draw_headphones_classic(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    s = size / 24.0
    painter.setPen(QtGui.QPen(fg, 2.1 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)

    painter.drawArc(QtCore.QRectF(4.0 * s, 3.5 * s, 16.0 * s, 15.0 * s), 0 * 16, 180 * 16)
    painter.drawLine(QtCore.QPointF(4.0 * s, 11.0 * s), QtCore.QPointF(4.0 * s, 15.5 * s))
    painter.drawLine(QtCore.QPointF(20.0 * s, 11.0 * s), QtCore.QPointF(20.0 * s, 15.5 * s))

    painter.setPen(QtGui.QPen(fg, 1.5 * s))
    painter.setBrush(accent)
    painter.drawRoundedRect(QtCore.QRectF(2.5 * s, 12.0 * s, 4.4 * s, 7.8 * s), 2.0 * s, 2.0 * s)
    painter.drawRoundedRect(QtCore.QRectF(17.1 * s, 12.0 * s, 4.4 * s, 7.8 * s), 2.0 * s, 2.0 * s)


def _draw_headphones_studio(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Large circular studio monitor cans with padded headband."""
    s = size / 24.0
    painter.setPen(QtGui.QPen(fg, 2.5 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    painter.drawArc(QtCore.QRectF(3.5 * s, 2.5 * s, 17.0 * s, 15.0 * s), 0 * 16, 180 * 16)

    painter.setPen(QtGui.QPen(fg, 1.6 * s))
    painter.setBrush(accent)
    painter.drawEllipse(QtCore.QPointF(5.5 * s, 15.5 * s), 3.6 * s, 4.4 * s)
    painter.drawEllipse(QtCore.QPointF(18.5 * s, 15.5 * s), 3.6 * s, 4.4 * s)

    painter.setPen(QtCore.Qt.PenStyle.NoPen)
    painter.setBrush(QtGui.QColor("#0f172a"))
    painter.drawEllipse(QtCore.QPointF(5.5 * s, 15.5 * s), 1.3 * s, 1.6 * s)
    painter.drawEllipse(QtCore.QPointF(18.5 * s, 15.5 * s), 1.3 * s, 1.6 * s)


def _draw_headphones_headset(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Over-ear headphones with boom microphone."""
    s = size / 24.0
    painter.setPen(QtGui.QPen(fg, 2.0 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    painter.drawArc(QtCore.QRectF(4.0 * s, 2.5 * s, 16.0 * s, 14.0 * s), 0 * 16, 180 * 16)
    painter.drawLine(QtCore.QPointF(4.0 * s, 9.5 * s), QtCore.QPointF(4.0 * s, 14.0 * s))
    painter.drawLine(QtCore.QPointF(20.0 * s, 9.5 * s), QtCore.QPointF(20.0 * s, 14.0 * s))

    painter.setPen(QtGui.QPen(fg, 1.5 * s))
    painter.setBrush(accent)
    painter.drawRoundedRect(QtCore.QRectF(2.5 * s, 10.2 * s, 4.2 * s, 6.8 * s), 1.8 * s, 1.8 * s)
    painter.drawRoundedRect(QtCore.QRectF(17.3 * s, 10.2 * s, 4.2 * s, 6.8 * s), 1.8 * s, 1.8 * s)

    # Boom arm from right cup to mouth mic pill
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    painter.setPen(QtGui.QPen(fg, 1.8 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.drawArc(QtCore.QRectF(8.0 * s, 12.0 * s, 11.4 * s, 8.6 * s), -90 * 16, 90 * 16)
    painter.setBrush(accent)
    painter.drawRoundedRect(QtCore.QRectF(9.5 * s, 19.2 * s, 4.2 * s, 2.5 * s), 1.2 * s, 1.2 * s)


def _draw_headphones_earbuds(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Pair of crisp in-ear monitor earbuds with stems."""
    s = size / 24.0
    for cx, tip_dir in ((7.2, -1.0), (16.8, 1.0)):
        painter.setPen(QtGui.QPen(fg, 1.8 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
        painter.setBrush(accent)
        painter.drawEllipse(QtCore.QPointF(cx * s, 8.5 * s), 3.6 * s, 4.0 * s)

        painter.setBrush(fg)
        painter.drawEllipse(QtCore.QPointF((cx + tip_dir * 2.8) * s, 7.2 * s), 1.9 * s, 2.4 * s)

        painter.setBrush(fg)
        stem_x = (cx - 1.1) * s
        painter.drawRoundedRect(QtCore.QRectF(stem_x, 11.5 * s, 2.2 * s, 8.8 * s), 1.0 * s, 1.0 * s)


def _draw_headphones_open_back(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Open-back audiophile headphones with grille bars."""
    s = size / 24.0
    painter.setPen(QtGui.QPen(fg, 2.1 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    painter.drawArc(QtCore.QRectF(3.8 * s, 3.0 * s, 16.4 * s, 15.0 * s), 0 * 16, 180 * 16)

    for x0 in (2.2, 16.8):
        painter.setPen(QtGui.QPen(fg, 1.5 * s))
        painter.setBrush(accent)
        painter.drawRoundedRect(QtCore.QRectF(x0 * s, 11.0 * s, 5.0 * s, 9.0 * s), 2.2 * s, 2.2 * s)
        painter.setPen(QtGui.QPen(QtGui.QColor("#0f172a"), 1.3 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
        for y in (13.4, 15.5, 17.6):
            painter.drawLine(QtCore.QPointF((x0 + 1.1) * s, y * s), QtCore.QPointF((x0 + 3.9) * s, y * s))


def _draw_headphones_sleek(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Minimalist solid unibody wireless headphones."""
    s = size / 24.0
    painter.setPen(QtGui.QPen(fg, 2.6 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    painter.drawArc(QtCore.QRectF(4.2 * s, 3.2 * s, 15.6 * s, 15.5 * s), 0 * 16, 180 * 16)

    painter.setPen(QtCore.Qt.PenStyle.NoPen)
    painter.setBrush(accent)
    painter.drawRoundedRect(QtCore.QRectF(2.2 * s, 11.5 * s, 4.8 * s, 8.6 * s), 2.4 * s, 2.4 * s)
    painter.drawRoundedRect(QtCore.QRectF(17.0 * s, 11.5 * s, 4.8 * s, 8.6 * s), 2.4 * s, 2.4 * s)
    painter.setBrush(fg)
    painter.drawRoundedRect(QtCore.QRectF(5.8 * s, 12.6 * s, 1.6 * s, 6.4 * s), 0.8 * s, 0.8 * s)
    painter.drawRoundedRect(QtCore.QRectF(16.6 * s, 12.6 * s, 1.6 * s, 6.4 * s), 0.8 * s, 0.8 * s)


# ---- Speaker Icon Painters ----


def _draw_stereo_bold(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Full-size dual desktop speakers matching Headphones footprint and boldness."""
    s = size / 24.0
    for x0 in (1.8, 13.0):
        painter.setPen(QtGui.QPen(fg, 1.9 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
        painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QtCore.QRectF(x0 * s, 2.8 * s, 9.2 * s, 18.4 * s), 2.0 * s, 2.0 * s)

        cx = (x0 + 4.6) * s
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.setBrush(fg)
        painter.drawEllipse(QtCore.QPointF(cx, 7.1 * s), 1.45 * s, 1.45 * s)

        painter.setBrush(accent)
        painter.drawEllipse(QtCore.QPointF(cx, 14.9 * s), 2.85 * s, 2.85 * s)
        painter.setBrush(QtGui.QColor("#0f172a"))
        painter.drawEllipse(QtCore.QPointF(cx, 14.9 * s), 1.05 * s, 1.05 * s)


def _draw_studio_monitor(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Bold full-height studio monitor cabinet with prominent filled woofer."""
    s = size / 24.0
    painter.setPen(QtGui.QPen(fg, 2.1 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QtCore.QRectF(3.5 * s, 2.0 * s, 17.0 * s, 20.0 * s), 2.8 * s, 2.8 * s)

    painter.setPen(QtCore.Qt.PenStyle.NoPen)
    painter.setBrush(fg)
    painter.drawEllipse(QtCore.QPointF(12.0 * s, 6.6 * s), 1.8 * s, 1.8 * s)

    painter.setBrush(accent)
    painter.drawEllipse(QtCore.QPointF(12.0 * s, 15.0 * s), 4.9 * s, 4.9 * s)
    painter.setBrush(QtGui.QColor("#0f172a"))
    painter.drawEllipse(QtCore.QPointF(12.0 * s, 15.0 * s), 1.9 * s, 1.9 * s)


def _draw_desk_pod(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Rounded desktop speaker pod with acoustic waves."""
    s = size / 24.0
    painter.setPen(QtGui.QPen(fg, 2.0 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.setBrush(accent)
    painter.drawRoundedRect(QtCore.QRectF(2.2 * s, 4.2 * s, 10.0 * s, 15.6 * s), 3.6 * s, 3.6 * s)

    painter.setPen(QtCore.Qt.PenStyle.NoPen)
    painter.setBrush(QtGui.QColor("#0f172a"))
    painter.drawEllipse(QtCore.QPointF(7.2 * s, 9.0 * s), 1.3 * s, 1.3 * s)
    painter.drawEllipse(QtCore.QPointF(7.2 * s, 14.6 * s), 2.4 * s, 2.4 * s)

    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    painter.setPen(QtGui.QPen(fg, 2.0 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.drawArc(QtCore.QRectF(11.6 * s, 7.6 * s, 5.6 * s, 8.8 * s), -58 * 16, 116 * 16)
    painter.drawArc(QtCore.QRectF(12.2 * s, 4.2 * s, 9.6 * s, 15.6 * s), -58 * 16, 116 * 16)


def _draw_soundbar(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Wide horizontal desktop soundbar speaker."""
    s = size / 24.0
    painter.setPen(QtGui.QPen(fg, 2.0 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QtCore.QRectF(1.8 * s, 6.8 * s, 20.4 * s, 10.4 * s), 3.2 * s, 3.2 * s)

    painter.setPen(QtCore.Qt.PenStyle.NoPen)
    painter.setBrush(accent)
    painter.drawEllipse(QtCore.QPointF(6.4 * s, 12.0 * s), 2.7 * s, 2.7 * s)
    painter.drawEllipse(QtCore.QPointF(17.6 * s, 12.0 * s), 2.7 * s, 2.7 * s)

    painter.setBrush(fg)
    painter.drawEllipse(QtCore.QPointF(12.0 * s, 12.0 * s), 1.3 * s, 1.3 * s)


def _draw_boombox(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Dual-driver horizontal desktop speaker unit with top handle bar."""
    s = size / 24.0
    painter.setPen(QtGui.QPen(fg, 1.9 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    # Top bridge handle
    painter.drawRoundedRect(QtCore.QRectF(7.0 * s, 3.5 * s, 10.0 * s, 3.5 * s), 1.4 * s, 1.4 * s)
    # Main body
    painter.drawRoundedRect(QtCore.QRectF(1.8 * s, 6.8 * s, 20.4 * s, 13.0 * s), 2.6 * s, 2.6 * s)

    painter.setPen(QtCore.Qt.PenStyle.NoPen)
    painter.setBrush(accent)
    painter.drawEllipse(QtCore.QPointF(6.8 * s, 13.3 * s), 3.2 * s, 3.2 * s)
    painter.drawEllipse(QtCore.QPointF(17.2 * s, 13.3 * s), 3.2 * s, 3.2 * s)
    painter.setBrush(QtGui.QColor("#0f172a"))
    painter.drawEllipse(QtCore.QPointF(6.8 * s, 13.3 * s), 1.1 * s, 1.1 * s)
    painter.drawEllipse(QtCore.QPointF(17.2 * s, 13.3 * s), 1.1 * s, 1.1 * s)


def _draw_speaker_waves(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Classic speaker cone on the left with curved sound waves on the right."""
    s = size / 24.0
    painter.setPen(
        QtGui.QPen(
            fg,
            1.6 * s,
            QtCore.Qt.PenStyle.SolidLine,
            QtCore.Qt.PenCapStyle.RoundCap,
            QtCore.Qt.PenJoinStyle.RoundJoin,
        )
    )
    painter.setBrush(fg)
    cone = QtGui.QPolygonF([
        QtCore.QPointF(2.2 * s, 8.8 * s),
        QtCore.QPointF(6.2 * s, 8.8 * s),
        QtCore.QPointF(11.8 * s, 3.6 * s),
        QtCore.QPointF(11.8 * s, 20.4 * s),
        QtCore.QPointF(6.2 * s, 15.2 * s),
        QtCore.QPointF(2.2 * s, 15.2 * s),
    ])
    painter.drawPolygon(cone)

    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    painter.setPen(QtGui.QPen(accent, 2.1 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.drawArc(QtCore.QRectF(11.0 * s, 7.5 * s, 6.2 * s, 9.0 * s), -58 * 16, 116 * 16)
    painter.drawArc(QtCore.QRectF(11.8 * s, 4.0 * s, 9.8 * s, 16.0 * s), -58 * 16, 116 * 16)


def _draw_mic(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    s = size / 24.0
    painter.setPen(QtGui.QPen(fg, 1.8 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.setBrush(accent)
    painter.drawRoundedRect(QtCore.QRectF(8.5 * s, 3.0 * s, 7.0 * s, 11.0 * s), 3.5 * s, 3.5 * s)
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    painter.drawArc(QtCore.QRectF(5.5 * s, 7.0 * s, 13.0 * s, 10.5 * s), 180 * 16, 180 * 16)
    painter.drawLine(QtCore.QPointF(12.0 * s, 17.5 * s), QtCore.QPointF(12.0 * s, 21.0 * s))
    painter.drawLine(QtCore.QPointF(8.5 * s, 21.0 * s), QtCore.QPointF(15.5 * s, 21.0 * s))


def _draw_bluetooth_symbol(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Crisp Bluetooth rune inside a rounded medallion pill."""
    s = size / 24.0
    painter.setPen(QtGui.QPen(fg, 1.5 * s))
    painter.setBrush(accent)
    painter.drawRoundedRect(QtCore.QRectF(4.2 * s, 2.2 * s, 15.6 * s, 19.6 * s), 7.8 * s, 7.8 * s)

    painter.setPen(
        QtGui.QPen(
            QtGui.QColor("#0f172a") if accent.lightness() > 140 else fg,
            2.0 * s,
            QtCore.Qt.PenStyle.SolidLine,
            QtCore.Qt.PenCapStyle.RoundCap,
            QtCore.Qt.PenJoinStyle.RoundJoin,
        )
    )
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    pts = [
        QtCore.QPointF(8.6 * s, 8.6 * s),
        QtCore.QPointF(15.2 * s, 14.8 * s),
        QtCore.QPointF(11.8 * s, 18.2 * s),
        QtCore.QPointF(11.8 * s, 5.8 * s),
        QtCore.QPointF(15.2 * s, 9.2 * s),
        QtCore.QPointF(8.6 * s, 15.4 * s),
    ]
    painter.drawPolyline(QtGui.QPolygonF(pts))


def _draw_hdmi_display(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Clean monitor display icon for HDMI / DisplayPort audio."""
    s = size / 24.0
    painter.setPen(QtGui.QPen(fg, 1.9 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QtCore.QRectF(2.2 * s, 3.2 * s, 19.6 * s, 13.6 * s), 2.2 * s, 2.2 * s)
    painter.drawLine(QtCore.QPointF(12.0 * s, 16.8 * s), QtCore.QPointF(12.0 * s, 20.5 * s))
    painter.drawLine(QtCore.QPointF(7.4 * s, 20.5 * s), QtCore.QPointF(16.6 * s, 20.5 * s))

    painter.setPen(QtCore.Qt.PenStyle.NoPen)
    painter.setBrush(accent)
    painter.drawRoundedRect(QtCore.QRectF(4.8 * s, 5.8 * s, 14.4 * s, 8.4 * s), 1.2 * s, 1.2 * s)


def _draw_usb_audio(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor) -> None:
    """Crisp USB audio DAC / adapter plug icon."""
    s = size / 24.0
    painter.setPen(QtGui.QPen(fg, 1.8 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.setBrush(accent)
    painter.drawRoundedRect(QtCore.QRectF(6.2 * s, 8.2 * s, 11.6 * s, 9.6 * s), 2.6 * s, 2.6 * s)
    painter.setBrush(fg)
    painter.drawRoundedRect(QtCore.QRectF(8.6 * s, 3.0 * s, 6.8 * s, 5.2 * s), 1.0 * s, 1.0 * s)
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    painter.drawLine(QtCore.QPointF(12.0 * s, 17.8 * s), QtCore.QPointF(12.0 * s, 21.4 * s))


def _draw_generic_badge(painter: QtGui.QPainter, size: int, fg: QtGui.QColor, accent: QtGui.QColor, icon_type: str) -> None:
    if icon_type == "virtual":
        s = size / 24.0
        painter.setPen(QtGui.QPen(fg, 1.9 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
        painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QtCore.QRectF(3.0 * s, 4.0 * s, 18.0 * s, 16.0 * s), 3.0 * s, 3.0 * s)
        painter.setBrush(accent)
        painter.drawEllipse(QtCore.QPointF(12.0 * s, 12.0 * s), 3.2 * s, 3.2 * s)
        return
    if icon_type == "bluetooth":
        _draw_headphones_earbuds(painter, size, fg, accent)
        return
    if icon_type == "hdmi":
        _draw_hdmi_display(painter, size, fg, accent)
        return
    if icon_type == "usb":
        _draw_usb_audio(painter, size, fg, accent)
        return
    _draw_speaker_waves(painter, size, fg, accent)


def _draw_mute_slash(painter: QtGui.QPainter, size: int) -> None:
    s = size / 24.0
    painter.setPen(QtGui.QPen(QtGui.QColor("#ef4444"), 2.4 * s, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
    painter.drawLine(QtCore.QPointF(3.5 * s, 20.5 * s), QtCore.QPointF(20.5 * s, 3.5 * s))


def _render_theme_symbolic_icon(theme_names: tuple[str, ...], fg: QtGui.QColor, muted: bool, tray_mode: bool) -> QtGui.QIcon | None:
    theme_icon = QtGui.QIcon()
    for name in theme_names:
        candidate = QtGui.QIcon.fromTheme(name)
        if not candidate.isNull():
            theme_icon = candidate
            break
    if theme_icon.isNull():
        return None

    icon = QtGui.QIcon()
    sizes = (22, 32, 48, 64) if tray_mode else (16, 22, 32)
    for size in sizes:
        base_pix = theme_icon.pixmap(size, size)
        if base_pix.isNull():
            continue
        tinted = QtGui.QPixmap(size, size)
        tinted.fill(QtCore.Qt.GlobalColor.transparent)
        p = QtGui.QPainter(tinted)
        p.drawPixmap(0, 0, base_pix)
        p.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_SourceIn)
        p.fillRect(tinted.rect(), QtGui.QColor("#94a3b8") if muted else fg)
        p.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_SourceOver)
        if muted:
            p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
            _draw_mute_slash(p, size)
        p.end()
        icon.addPixmap(tinted)
    return icon if not icon.isNull() else None


def _render_custom_file_icon(path_str: str, muted: bool, tray_mode: bool) -> QtGui.QIcon | None:
    if not path_str:
        return None
    custom_path = Path(path_str).expanduser()
    if not custom_path.is_file():
        return None
    loaded = QtGui.QIcon(str(custom_path))
    if loaded.isNull():
        return None
    if not muted:
        return loaded

    icon = QtGui.QIcon()
    sizes = (22, 32, 48, 64) if tray_mode else (16, 22, 32)
    for size in sizes:
        pix = loaded.pixmap(size, size)
        if pix.isNull():
            continue
        out = QtGui.QPixmap(pix)
        p = QtGui.QPainter(out)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        _draw_mute_slash(p, size)
        p.end()
        icon.addPixmap(out)
    return icon if not icon.isNull() else loaded


_STYLE_PAINTERS = {
    "classic": _draw_headphones_classic,
    "studio_cans": _draw_headphones_studio,
    "headset_mic": _draw_headphones_headset,
    "earbuds": _draw_headphones_earbuds,
    "open_back": _draw_headphones_open_back,
    "sleek_arc": _draw_headphones_sleek,
    "stereo_bold": _draw_stereo_bold,
    "studio_monitor": _draw_studio_monitor,
    "desk_pod": _draw_desk_pod,
    "soundbar": _draw_soundbar,
    "boombox": _draw_boombox,
    "speaker_waves": _draw_speaker_waves,
    "bt_badge": _draw_bluetooth_symbol,
    "display": _draw_hdmi_display,
    "usb_plug": _draw_usb_audio,
}


def _theme_names_for_type(icon_type: str) -> tuple[str, ...]:
    if icon_type == "headphones":
        return ("audio-headphones-symbolic", "audio-headphones")
    if icon_type == "bluetooth":
        return ("audio-headphones-bluetooth-symbolic", "audio-headset-bluetooth", "audio-headphones-symbolic")
    if icon_type == "hdmi":
        return ("video-display-symbolic", "audio-speakers-symbolic")
    if icon_type == "usb":
        return ("audio-card-symbolic", "audio-headset-symbolic", "audio-speakers-symbolic")
    return ("audio-speakers-symbolic", "audio-volume-high-symbolic", "audio-speakers")


def render_endpoint_icon(
    icon_type: str,
    muted: bool = False,
    tray_mode: bool = False,
    config: AppConfig | None = None,
    endpoint_id: str | None = None,
    headphones_style_override: str | None = None,
    headphones_color_override: str | None = None,
    speakers_style_override: str | None = None,
    speakers_color_override: str | None = None,
    style_override: str | None = None,
    color_override: str | None = None,
    custom_path_override: str | None = None,
) -> QtGui.QIcon:
    """Render a multi-size crisp QIcon for the given endpoint icon type and style preferences."""
    hp_style = headphones_style_override or (config.headphones_icon_style if config else "classic")
    hp_color = headphones_color_override or (config.headphones_color_style if config else "blue_accent")
    spk_style = speakers_style_override or (config.speakers_icon_style if config else "stereo_bold")
    spk_color = speakers_color_override or (config.speakers_color_style if config else "monochrome")
    bt_style = config.bluetooth_icon_style if config else "earbuds"
    bt_color = config.bluetooth_color_style if config else "blue_accent"

    pref = config.get_endpoint_icon_pref(endpoint_id) if (config is not None and endpoint_id) else None

    resolved_style: str | None = style_override
    resolved_color: str | None = color_override
    resolved_custom_path = custom_path_override or ""

    if icon_type == "headphones":
        resolved_style = style_override or hp_style
        resolved_color = color_override or hp_color
        if not resolved_custom_path and config is not None:
            resolved_custom_path = config.custom_headphones_icon_path
    elif icon_type in ("speakers", "lineout"):
        resolved_style = style_override or spk_style
        resolved_color = color_override or spk_color
        if not resolved_custom_path and config is not None:
            resolved_custom_path = config.custom_speakers_icon_path
    elif pref is not None:
        if resolved_style is None and pref.style:
            resolved_style = pref.style
        if resolved_color is None and pref.color_style:
            resolved_color = pref.color_style
        if not resolved_custom_path and pref.custom_path:
            resolved_custom_path = pref.custom_path
    elif icon_type == "bluetooth":
        resolved_style = resolved_style or bt_style
        resolved_color = resolved_color or bt_color
        if not resolved_custom_path and config is not None:
            resolved_custom_path = config.custom_bluetooth_icon_path
    elif icon_type in ("usb", "hdmi"):
        def_style, def_color = default_style_for_type(icon_type)
        resolved_style = resolved_style or def_style
        resolved_color = resolved_color or def_color

    fg, accent = _tray_colors(
        icon_type,
        muted,
        headphones_color=hp_color,
        speakers_color=spk_color,
        color_style_override=resolved_color,
    )

    if resolved_style == "custom" and resolved_custom_path:
        custom_icon = _render_custom_file_icon(resolved_custom_path, muted, tray_mode)
        if custom_icon is not None:
            return custom_icon
    elif resolved_style == "theme":
        themed = _render_theme_symbolic_icon(_theme_names_for_type(icon_type), fg, muted, tray_mode)
        if themed is not None:
            return themed

    icon = QtGui.QIcon()
    sizes = (22, 32, 48, 64) if tray_mode else (16, 22, 32)
    painter_fn = _STYLE_PAINTERS.get(resolved_style or "")

    for size in sizes:
        pixmap = QtGui.QPixmap(size, size)
        pixmap.fill(QtCore.Qt.GlobalColor.transparent)
        painter = QtGui.QPainter(pixmap)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)

        if icon_type == "mic":
            _draw_mic(painter, size, fg, accent)
        elif painter_fn is not None:
            painter_fn(painter, size, fg, accent)
        else:
            _draw_generic_badge(painter, size, fg, accent, icon_type)

        if muted:
            _draw_mute_slash(painter, size)

        painter.end()
        icon.addPixmap(pixmap)
    return icon


def get_app_icon() -> QtGui.QIcon:
    """Return the main application window/desktop icon."""
    svg_path = ASSETS_DIR / "headphone-switch.svg"
    if svg_path.is_file():
        icon = QtGui.QIcon(str(svg_path))
        if not icon.isNull():
            return icon
    return render_endpoint_icon("headphones", tray_mode=True)


def get_osd_icon_name(icon_type: str, muted: bool = False) -> str:
    """Return a Freedesktop icon theme name suitable for KDE Plasma OSD."""
    if muted:
        return "audio-volume-muted"
    mapping = {
        "headphones": "audio-headphones",
        "speakers": "audio-speakers",
        "lineout": "audio-speakers",
        "hdmi": "video-display",
        "bluetooth": "audio-headphones",
        "usb": "audio-card",
        "mic": "audio-input-microphone",
        "virtual": "audio-card",
    }
    return mapping.get(icon_type, "audio-volume-high")

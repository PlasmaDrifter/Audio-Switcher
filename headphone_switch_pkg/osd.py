"""On-Screen Display (KDE Plasma OSD) and desktop notification feedback."""

from __future__ import annotations

from PyQt6 import QtWidgets

from headphone_switch_pkg import APP_NAME
from headphone_switch_pkg.icons import get_osd_icon_name


def show_kde_osd(icon_name: str, text: str) -> bool:
    """Display text and icon via KDE Plasma's org.kde.osdService D-Bus interface."""
    try:
        import dbus  # type: ignore[import-untyped]
    except ImportError:
        return False

    try:
        bus = dbus.SessionBus()
        obj = bus.get_object("org.kde.plasmashell", "/org/kde/osdService")
        osd = dbus.Interface(obj, "org.kde.osdService")
        osd.showText(icon_name, text)
        return True
    except dbus.DBusException:
        return False


def show_switch_feedback(
    label: str,
    icon_type: str,
    muted: bool = False,
    subtitle: str = "",
    use_osd: bool = True,
    use_notification: bool = False,
    tray_icon: QtWidgets.QSystemTrayIcon | None = None,
) -> None:
    """Present non-blocking visual confirmation after switching audio output."""
    icon_name = get_osd_icon_name(icon_type, muted=muted)
    osd_ok = False
    if use_osd:
        osd_ok = show_kde_osd(icon_name, label)

    if (use_notification or (use_osd and not osd_ok)) and tray_icon is not None and tray_icon.supportsMessages():
        body = f"Switched to {label}" if not subtitle else f"Switched to {label} ({subtitle})"
        tray_icon.showMessage(APP_NAME, body, QtWidgets.QSystemTrayIcon.MessageIcon.Information, 2200)

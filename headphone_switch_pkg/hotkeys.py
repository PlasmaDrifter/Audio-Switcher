"""Global shortcut integration via KDE KGlobalAccel D-Bus API."""

from __future__ import annotations

from typing import Any

from PyQt6 import QtCore, QtDBus, QtGui

from headphone_switch_pkg import APP_NAME, COMPONENT_ID
from headphone_switch_pkg.config import HotkeysConfig

try:
    import dbus as _dbus_module  # type: ignore[import-untyped]
    _DBUS_EXC: tuple[type[BaseException], ...] = (_dbus_module.DBusException, OSError, ValueError)
except ImportError:
    _dbus_module = None
    _DBUS_EXC = (OSError, ValueError)


ACTION_TOGGLE = "toggle_output"
ACTION_SLOT_A = "switch_slot_a"
ACTION_SLOT_B = "switch_slot_b"
ACTION_SLOT_C = "switch_slot_c"

ACTION_LABELS: dict[str, str] = {
    ACTION_TOGGLE: "Cycle / Toggle Primary Audio Output",
    ACTION_SLOT_A: "Switch to Quick Slot A",
    ACTION_SLOT_B: "Switch to Quick Slot B",
    ACTION_SLOT_C: "Switch to Quick Slot C",
}


def key_sequence_to_int(seq_str: str) -> int | None:
    """Convert a Qt key sequence string (e.g. 'Ctrl+Alt+H') into a Qt combined key int."""
    cleaned = seq_str.strip()
    if not cleaned:
        return None
    seq = QtGui.QKeySequence.fromString(cleaned, QtGui.QKeySequence.SequenceFormat.PortableText)
    if seq.isEmpty():
        seq = QtGui.QKeySequence(cleaned)
    if seq.isEmpty():
        return None
    return int(seq[0].toCombined())


def int_to_key_sequence(code: int) -> str:
    """Convert a Qt combined key int into a portable QKeySequence string."""
    if not code:
        return ""
    return QtGui.QKeySequence(code).toString(QtGui.QKeySequence.SequenceFormat.PortableText)


class HotkeyManager(QtCore.QObject):
    """Registers and listens for system-wide shortcuts via org.kde.kglobalaccel."""

    hotkey_triggered = QtCore.pyqtSignal(str)
    shortcut_changed_externally = QtCore.pyqtSignal(str, str)

    def __init__(self, parent: QtCore.QObject | None = None) -> None:
        super().__init__(parent)
        self._dbus_mod: Any = None
        self._kga: Any = None
        self._component_path: str = ""
        self._signal_connected: bool = False
        self._change_signal_connected: bool = False
        self.available: bool = False
        self.unavailable_reason: str = ""
        self._init_dbus()

    def _init_dbus(self) -> None:
        if _dbus_module is None:
            self.unavailable_reason = "dbus-python is not installed"
            return

        try:
            bus = _dbus_module.SessionBus()
            obj = bus.get_object("org.kde.kglobalaccel", "/kglobalaccel")
            self._kga = _dbus_module.Interface(obj, "org.kde.KGlobalAccel")
            self._dbus_mod = _dbus_module
            self.available = True
        except _DBUS_EXC as exc:
            self.unavailable_reason = f"KDE GlobalAccel service unavailable ({exc})"
            self.available = False

    @staticmethod
    def _action_id(action_key: str, dbus_mod: Any) -> Any:
        friendly = ACTION_LABELS.get(action_key, action_key)
        return dbus_mod.Array([COMPONENT_ID, action_key, APP_NAME, friendly], signature="s")

    def check_conflict(self, seq_str: str, ignore_action: str = "") -> str | None:
        """Return a human-readable conflict description if seq_str is already bound globally."""
        if not self.available or self._kga is None or self._dbus_mod is None:
            return None
        code = key_sequence_to_int(seq_str)
        if code is None:
            return None
        try:
            entries = self._kga.getGlobalShortcutsByKey(self._dbus_mod.Int32(code))
        except _DBUS_EXC:
            return None
        for entry in entries:
            if len(entry) < 4:
                continue
            # KGlobalAccel tuple layout: (action_unique, action_friendly, comp_unique, comp_friendly, ...)
            action_unique = str(entry[0])
            action_friendly = str(entry[1]) or action_unique
            comp_unique = str(entry[2])
            comp_friendly = str(entry[3]) or comp_unique
            if comp_unique == COMPONENT_ID and action_unique == ignore_action:
                continue
            return f"{comp_friendly}: {action_friendly}"
        return None

    def is_available_shortcut(self, seq_str: str) -> bool:
        """Return True if the shortcut is free in KGlobalAccel (or backend unavailable)."""
        return self.check_conflict(seq_str) is None

    def apply_hotkeys(self, hotkeys: HotkeysConfig) -> dict[str, str]:
        """Register actions and apply configured global shortcuts.

        Returns a mapping of action_key -> error message for any failed registrations.
        """
        errors: dict[str, str] = {}
        if not self.available or self._kga is None or self._dbus_mod is None:
            if self.unavailable_reason:
                errors[ACTION_TOGGLE] = self.unavailable_reason
            return errors

        dbus_mod = self._dbus_mod
        mapping = {
            ACTION_TOGGLE: hotkeys.toggle_output,
            ACTION_SLOT_A: hotkeys.slot_a,
            ACTION_SLOT_B: hotkeys.slot_b,
            ACTION_SLOT_C: hotkeys.slot_c,
        }

        for action_key, seq_str in mapping.items():
            action_id = self._action_id(action_key, dbus_mod)
            try:
                self._kga.doRegister(action_id)
                code = key_sequence_to_int(seq_str)
                if seq_str.strip() and code is None:
                    errors[action_key] = f"Invalid key sequence: {seq_str!r}"
                    continue
                desired = [code] if code is not None else []
                key_array = (
                    dbus_mod.Array([dbus_mod.Int32(c) for c in desired], signature="i")
                    if desired
                    else dbus_mod.Array([], signature="i")
                )
                # Ensure action is registered/active, then overwrite persisted KDE binding if it differs.
                self._kga.setShortcut(action_id, key_array, dbus_mod.UInt32(2))
                current = [int(k) for k in self._kga.shortcut(action_id)]
                if current != desired:
                    self._kga.setForeignShortcut(action_id, key_array)
                    verified = [int(k) for k in self._kga.shortcut(action_id)]
                    if verified != desired:
                        errors[action_key] = f"KDE rejected shortcut {seq_str!r}; active binding remains {int_to_key_sequence(verified[0]) if verified else 'none'}"
            except _DBUS_EXC as exc:
                errors[action_key] = str(exc)

        self._connect_signals()
        return errors

    def _connect_signals(self) -> None:
        if self._kga is None:
            return
        qt_bus = QtDBus.QDBusConnection.sessionBus()
        if not qt_bus.isConnected():
            return

        if not self._signal_connected:
            try:
                self._component_path = str(self._kga.getComponent(COMPONENT_ID))
            except _DBUS_EXC:
                self._component_path = ""
            if self._component_path:
                self._signal_connected = qt_bus.connect(
                    "org.kde.kglobalaccel",
                    self._component_path,
                    "org.kde.kglobalaccel.Component",
                    "globalShortcutPressed",
                    self._on_global_shortcut_pressed,
                )

        if not self._change_signal_connected:
            self._change_signal_connected = qt_bus.connect(
                "org.kde.kglobalaccel",
                "/kglobalaccel",
                "org.kde.KGlobalAccel",
                "yourShortcutGotChanged",
                self._on_shortcut_got_changed,
            )

    @QtCore.pyqtSlot(str, str, "qlonglong")
    def _on_global_shortcut_pressed(self, component_unique: str, action_unique: str, _timestamp: int) -> None:
        if component_unique == COMPONENT_ID:
            self.hotkey_triggered.emit(action_unique)

    @QtCore.pyqtSlot("QStringList", "QList<int>")
    def _on_shortcut_got_changed(self, action_id: list[str], new_keys: list[int]) -> None:
        if len(action_id) >= 2 and action_id[0] == COMPONENT_ID:
            key_str = int_to_key_sequence(new_keys[0]) if new_keys else ""
            self.shortcut_changed_externally.emit(action_id[1], key_str)

    def shutdown(self) -> None:
        """Mark component inactive when application exits while preserving saved KDE shortcuts."""
        if not self.available or self._kga is None or self._dbus_mod is None:
            return
        for action_key in ACTION_LABELS:
            try:
                self._kga.setInactive(self._action_id(action_key, self._dbus_mod))
            except _DBUS_EXC:
                continue

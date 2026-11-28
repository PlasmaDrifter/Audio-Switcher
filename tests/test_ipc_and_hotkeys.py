"""Tests for local IPC server/client and KDE global shortcut helper logic."""

from __future__ import annotations

from typing import Any

from headphone_switch_pkg.config import HotkeysConfig
from headphone_switch_pkg.hotkeys import (
    ACTION_SLOT_A,
    ACTION_SLOT_C,
    ACTION_TOGGLE,
    HotkeyManager,
    int_to_key_sequence,
    key_sequence_to_int,
)
from headphone_switch_pkg.ipc import IPCServer, send_ipc_command


class _FakeDbusMod:
    class DBusException(Exception):
        pass

    @staticmethod
    def Array(items: list[Any], signature: str = "") -> list[Any]:
        _ = signature
        return list(items)

    @staticmethod
    def Int32(val: int) -> int:
        return int(val)

    @staticmethod
    def UInt32(val: int) -> int:
        return int(val)


class _FakeKga:
    def __init__(self, preloaded_stale: dict[str, list[int]] | None = None) -> None:
        self.registered: list[list[str]] = []
        self.shortcuts: dict[str, list[int]] = dict(preloaded_stale or {})
        self.foreign_calls: list[tuple[str, list[int]]] = []
        self.conflicts: dict[int, list[tuple[str, str, str, str]]] = {}

    def doRegister(self, action_id: list[str]) -> None:
        self.registered.append(action_id)

    def setShortcut(self, action_id: list[str], keys: list[int], flags: int) -> list[int]:
        _ = flags
        # Simulate KGlobalAccel keeping a previously saved shortcut during setShortcut
        if action_id[1] not in self.shortcuts:
            self.shortcuts[action_id[1]] = list(keys)
        return list(self.shortcuts[action_id[1]])

    def setForeignShortcut(self, action_id: list[str], keys: list[int]) -> None:
        self.shortcuts[action_id[1]] = list(keys)
        self.foreign_calls.append((action_id[1], list(keys)))

    def shortcut(self, action_id: list[str]) -> list[int]:
        return list(self.shortcuts.get(action_id[1], []))

    def getComponent(self, comp_id: str) -> str:
        return f"/component/{comp_id.replace('-', '_')}"

    def getGlobalShortcutsByKey(self, code: int) -> list[tuple[str, str, str, str]]:
        return self.conflicts.get(code, [])

    def setInactive(self, action_id: list[str]) -> None:
        _ = action_id


def test_key_sequence_roundtrip(qapp) -> None:
    _ = qapp
    code = key_sequence_to_int("Ctrl+Alt+H")
    assert code is not None
    assert int_to_key_sequence(code) == "Ctrl+Alt+H"
    assert key_sequence_to_int("") is None


def test_hotkey_manager_apply_and_conflict_check(qapp, monkeypatch) -> None:
    _ = qapp
    stale_code = key_sequence_to_int("Ctrl+Alt+H")
    assert stale_code is not None
    fake_kga = _FakeKga(preloaded_stale={ACTION_TOGGLE: [stale_code]})
    monkeypatch.setattr(HotkeyManager, "_init_dbus", lambda self: None)
    mgr = HotkeyManager()
    mgr.available = True
    mgr._dbus_mod = _FakeDbusMod
    mgr._kga = fake_kga
    monkeypatch.setattr(mgr, "_connect_signals", lambda: None)

    hk_cfg = HotkeysConfig(toggle_output="Ctrl+Shift+X", slot_a="Ctrl+F9", slot_b="", slot_c="Ctrl+F11")
    errors = mgr.apply_hotkeys(hk_cfg)
    assert errors == {}
    assert len(fake_kga.registered) == 4
    new_code = key_sequence_to_int("Ctrl+Shift+X")
    assert new_code is not None
    # Stale Ctrl+Alt+H must have been overwritten via setForeignShortcut
    assert fake_kga.shortcuts[ACTION_TOGGLE] == [new_code]
    assert (ACTION_TOGGLE, [new_code]) in fake_kga.foreign_calls
    assert len(fake_kga.shortcuts[ACTION_SLOT_A]) == 1
    assert fake_kga.shortcuts["switch_slot_b"] == []
    assert len(fake_kga.shortcuts[ACTION_SLOT_C]) == 1

    code = key_sequence_to_int("Ctrl+Alt+H")
    assert code is not None
    # KGlobalAccel tuple layout: (action_unique, action_friendly, comp_unique, comp_friendly)
    fake_kga.conflicts[code] = [
        (ACTION_TOGGLE, "Toggle Primary Audio Output", "headphone-switch", "Headphone Switch"),
    ]
    assert mgr.check_conflict("Ctrl+Alt+H", ignore_action=ACTION_TOGGLE) is None

    fake_kga.conflicts[code].append(("show_grid", "Desktop Grid", "kwin", "KWin"))
    assert mgr.check_conflict("Ctrl+Alt+H", ignore_action=ACTION_TOGGLE) == "KWin: Desktop Grid"
    assert mgr.is_available_shortcut("Ctrl+Alt+H") is False


def test_ipc_server_and_client_roundtrip(qtbot, tmp_path) -> None:
    sock_name = f"hs-test-{tmp_path.name}"
    received: list[str] = []

    def handler(cmd: str) -> str:
        received.append(cmd)
        if cmd == "ping":
            return "ok:pong"
        if cmd == "toggle":
            return "ok:Headphones"
        return f"err:bad:{cmd}"

    server = IPCServer(handler=handler, socket_name=sock_name)
    assert server.start() is True
    try:
        import threading

        results: list[str | None] = []

        def _client() -> None:
            results.append(send_ipc_command("toggle", socket_name=sock_name, timeout_ms=1000))
            results.append(send_ipc_command("ping", socket_name=sock_name, timeout_ms=1000))

        thread = threading.Thread(target=_client, daemon=True)
        thread.start()
        qtbot.waitUntil(lambda: len(results) == 2, timeout=2000)
        thread.join(timeout=1.0)
        assert results == ["ok:Headphones", "ok:pong"]
        assert received == ["toggle", "ping"]
    finally:
        server.stop()

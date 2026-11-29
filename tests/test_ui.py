"""PyQt6 UI tests for RenameDialog, SettingsDialog, and HeadphoneSwitchTrayApp."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from PyQt6 import QtCore, QtWidgets

from headphone_switch_pkg.audio import AudioBackend, smart_initialize_config
from headphone_switch_pkg.config import AppConfig, EndpointAlias
from headphone_switch_pkg.hotkeys import ACTION_SLOT_C, ACTION_TOGGLE
from headphone_switch_pkg.icons import render_endpoint_icon
from headphone_switch_pkg.ui.rename_dialog import RenameDialog
from headphone_switch_pkg.ui.settings_dialog import SettingsDialog
from headphone_switch_pkg.ui.tray_app import HeadphoneSwitchTrayApp


def test_rename_dialog_edits_and_resets_alias(qtbot, fake_runner) -> None:
    snap = AudioBackend(runner=fake_runner).get_snapshot()
    ep = snap.outputs[1]  # analog-output-lineout
    dlg = RenameDialog(ep, EndpointAlias(custom_name="Headphones", icon_type="headphones"))
    qtbot.addWidget(dlg)

    dlg.name_edit.setText("Studio Cans")
    idx = dlg.icon_combo.findData("bluetooth")
    dlg.icon_combo.setCurrentIndex(idx)
    dlg.hidden_checkbox.setChecked(True)

    alias = dlg.result_alias()
    assert alias.custom_name == "Studio Cans"
    assert alias.icon_type == "bluetooth"
    assert alias.hidden is True

    qtbot.mouseClick(dlg.reset_name_btn, QtCore.Qt.MouseButton.LeftButton)
    reset_alias = dlg.result_alias()
    assert reset_alias.custom_name == ""
    assert reset_alias.icon_type == "auto"


def test_settings_dialog_rename_swap_and_apply(qtbot, monkeypatch, tmp_path: Path, fake_runner) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    backend = AudioBackend(runner=fake_runner)
    snap = backend.get_snapshot()
    cfg = AppConfig()
    smart_initialize_config(cfg, snap)

    mock_hk = MagicMock()
    mock_hk.available = True
    mock_hk.check_conflict.return_value = None

    applied: list[AppConfig] = []
    dlg = SettingsDialog(
        config=cfg,
        snapshot=snap,
        hotkey_manager=mock_hk,
        on_apply=lambda updated, _auto: applied.append(updated),
        on_switch_endpoint=lambda _eid: None,
        on_toggle_now=lambda: None,
        on_refresh_snapshot=backend.get_snapshot,
    )
    qtbot.addWidget(dlg)

    # Check initial outputs populated (2 available outputs: sunshine-stream + lineout + headphones = 3)
    assert dlg.table.rowCount() == 3

    # Switch filter to Inputs (only available Rear Mic by default)
    dlg.kind_inputs_btn.setChecked(True)
    assert dlg.table.rowCount() == 1
    assert "Rear Microphone" in dlg.table.item(0, 0).text()

    # Toggle unplugged ports on -> Front Mic also appears
    dlg.show_unavail_chk.setChecked(True)
    assert dlg.table.rowCount() == 2

    # Swap A and B slots
    old_a = dlg._working_config.slot_a_id
    old_b = dlg._working_config.slot_b_id
    qtbot.mouseClick(dlg.swap_slots_btn, QtCore.Qt.MouseButton.LeftButton)
    assert dlg._working_config.slot_a_id == old_b
    assert dlg._working_config.slot_b_id == old_a

    # Change hotkey, speaker & headphone icon styles/colors, and apply
    dlg.toggle_hk.set_sequence_text("Meta+Alt+H")
    dlg.tabs.setCurrentIndex(2)
    dlg._on_speaker_style_selected("soundbar")
    dlg._on_headphone_style_selected("headset_mic")
    color_idx = dlg.speaker_color_combo.findData("blue_accent")
    dlg.speaker_color_combo.setCurrentIndex(color_idx)
    hp_color_idx = dlg.headphone_color_combo.findData("monochrome")
    dlg.headphone_color_combo.setCurrentIndex(hp_color_idx)
    dlg.tabs.setCurrentIndex(1)
    dlg.show()
    qtbot.waitUntil(lambda: dlg.toggle_hk.clear_btn.height() >= 30, timeout=1000)
    assert dlg.toggle_hk.seq_edit.height() >= 30

    # Internal duplicate hotkey conflict detection
    dlg.slot_a_hk.set_sequence_text("Meta+Alt+H")
    assert dlg.slot_a_hk.current_conflict() is not None
    assert len(dlg._collect_hotkey_conflicts()) == 2
    dlg.slot_a_hk.clear()
    assert dlg._collect_hotkey_conflicts() == []

    dlg._apply_changes(silent=True)
    assert len(applied) == 1
    assert applied[0].hotkeys.toggle_output == "Meta+Alt+H"
    assert applied[0].speakers_icon_style == "soundbar"
    assert applied[0].speakers_color_style == "blue_accent"
    assert applied[0].headphones_icon_style == "headset_mic"
    assert applied[0].headphones_color_style == "monochrome"


def test_tray_app_left_click_hotkey_and_ipc_toggle(qtbot, monkeypatch, tmp_path: Path, fake_runner) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setattr("headphone_switch_pkg.ui.tray_app.show_switch_feedback", lambda **_kwargs: None)

    mock_monitor = MagicMock()
    mock_monitor.audio_changed = MagicMock()
    monkeypatch.setattr("headphone_switch_pkg.ui.tray_app.AudioMonitor", lambda parent=None: mock_monitor)

    mock_ipc = MagicMock()
    monkeypatch.setattr("headphone_switch_pkg.ui.tray_app.IPCServer", lambda handler, parent=None: mock_ipc)

    mock_hk = MagicMock()
    mock_hk.available = True
    mock_hk.is_available_shortcut.return_value = True
    mock_hk.hotkey_triggered = MagicMock()
    mock_hk.shortcut_changed_externally = MagicMock()
    monkeypatch.setattr("headphone_switch_pkg.ui.tray_app.HotkeyManager", lambda parent=None: mock_hk)

    backend = AudioBackend(runner=fake_runner)
    tray_app = HeadphoneSwitchTrayApp(backend=backend)

    try:
        assert "Active: Headphones" in tray_app.tray_icon.toolTip()
        assert "Next Toggle: Line Out" in tray_app.tray_icon.toolTip()

        # Left-click toggles to Line Out
        tray_app._on_tray_activated(QtWidgets.QSystemTrayIcon.ActivationReason.Trigger)
        assert fake_runner.active_ports["alsa_output.pci-0000_0b_00.4.analog-stereo"] == "analog-output-lineout"
        assert "Active: Line Out" in tray_app.tray_icon.toolTip()

        # Hotkey trigger toggles back to Headphones
        tray_app._on_hotkey_triggered(ACTION_TOGGLE)
        assert fake_runner.active_ports["alsa_output.pci-0000_0b_00.4.analog-stereo"] == "analog-output-headphones"
        assert "Active: Headphones" in tray_app.tray_icon.toolTip()

        # IPC command switches via port/system name
        reply = tray_app.handle_ipc_command("switch:Line Out")
        assert reply == "ok:Line Out"
        assert fake_runner.active_ports["alsa_output.pci-0000_0b_00.4.analog-stereo"] == "analog-output-lineout"

        # Verify right-click menu lists all available outputs, highlights active one, and has no 'Switch to'
        menu_actions = [act for act in tray_app.menu.actions() if not act.isSeparator()]
        menu_texts = [act.text() for act in menu_actions]
        assert menu_texts == [
            "Headphones  [Ctrl+Alt+H]",
            "Line Out  (Active - 30%)",
            "Sunshine Stream",
            "Settings...",
            "Start on Login",
            "Quit",
        ]
        assert all("Switch to" not in text for text in menu_texts)
        assert menu_actions[0].isChecked() is False
        assert menu_actions[1].isChecked() is True
        assert menu_actions[1].font().bold() is True
        assert menu_actions[2].isChecked() is False

        # Clicking another available output directly from the menu switches to it
        menu_actions[2].trigger()
        assert fake_runner.default_sink == "sunshine-stream"
        updated_actions = [act for act in tray_app.menu.actions() if not act.isSeparator()]
        assert updated_actions[2].text() == "Sunshine Stream  (Active - 82%)"
        assert updated_actions[2].isChecked() is True
        assert updated_actions[2].font().bold() is True

        # Switch back to Line Out before testing dynamic additions
        tray_app.handle_ipc_command("switch:Line Out")

        # Updating tray_sort_name recreates the tray icon cleanly
        updated = tray_app.config
        from dataclasses import replace

        new_cfg = replace(updated, tray_sort_name="K - Headphone Switch")
        tray_app._apply_settings(new_cfg, False)
        assert tray_app.config.tray_sort_name == "K - Headphone Switch"

        # Dynamically connecting Bluetooth earbuds adds them on the fly (even via menu.aboutToShow)
        bt_id = "sink::bluez_output.58_FC_C6_9C_8A_2F.1::headset-output"
        tray_app.config.set_custom_name(bt_id, "Earbuds", "auto")
        tray_app.config.slot_c_id = bt_id
        tray_app.config.hotkeys.slot_c = "Ctrl+F11"
        fake_runner.add_bluetooth_earbuds()
        tray_app._on_menu_about_to_show()

        menu_texts_bt = [act.text() for act in tray_app.menu.actions() if not act.isSeparator()]
        # Line Out (Slot B) is active, so next toggle target is Earbuds (Slot C)
        assert "Earbuds  [Ctrl+Alt+H]" in menu_texts_bt
        assert "Headphones" in menu_texts_bt
        assert "Line Out  (Active - 30%)" in menu_texts_bt

        # Direct Slot C hotkey switches straight to Earbuds and highlights it in the menu
        tray_app._on_hotkey_triggered(ACTION_SLOT_C)
        assert fake_runner.default_sink == "bluez_output.58_FC_C6_9C_8A_2F.1"
        bt_active_texts = [act.text() for act in tray_app.menu.actions() if not act.isSeparator()]
        assert "Earbuds  (Active - 76%)" in bt_active_texts

        # Toggle from Earbuds cycles back to Slot A (Headphones), leaving Earbuds with its direct Slot C hint
        tray_app._on_hotkey_triggered(ACTION_TOGGLE)
        assert fake_runner.active_ports["alsa_output.pci-0000_0b_00.4.analog-stereo"] == "analog-output-headphones"
        menu_texts_hp = [act.text() for act in tray_app.menu.actions() if not act.isSeparator()]
        assert "Headphones  (Active - 30%)" in menu_texts_hp
        assert "Earbuds  [Ctrl+F11]" in menu_texts_hp

        # Disconnecting Bluetooth removes it from the tray menu on the fly
        fake_runner.remove_bluetooth_earbuds()
        tray_app._on_menu_about_to_show()
        texts_after_disconnect = [act.text() for act in tray_app.menu.actions() if not act.isSeparator()]
        assert not any("Earbuds" in text for text in texts_after_disconnect)
    finally:
        tray_app.tray_icon.hide()


def test_dynamic_bluetooth_tray_icons_tab_updates_live(qtbot, monkeypatch, tmp_path: Path, fake_runner) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    backend = AudioBackend(runner=fake_runner)
    snap0 = backend.get_snapshot()
    cfg = AppConfig()
    smart_initialize_config(cfg, snap0)

    mock_hk = MagicMock()
    mock_hk.available = True
    mock_hk.check_conflict.return_value = None

    applied: list[AppConfig] = []
    dlg = SettingsDialog(
        config=cfg,
        snapshot=snap0,
        hotkey_manager=mock_hk,
        on_apply=lambda updated, _auto: applied.append(updated),
        on_switch_endpoint=lambda _eid: None,
        on_toggle_now=lambda: None,
        on_refresh_snapshot=backend.get_snapshot,
    )
    qtbot.addWidget(dlg)

    # Without dynamic Bluetooth/USB/HDMI hardware connected, only Headphones + Speakers previews exist
    assert len(dlg._dynamic_group_widgets) == 0
    assert len(dlg._preview_slots) == 2

    # Connect Bluetooth earbuds -> Tab 3 dynamically adds card + live preview slot
    bt_id = "sink::bluez_output.58_FC_C6_9C_8A_2F.1::headset-output"
    fake_runner.add_bluetooth_earbuds()
    dlg._working_config.set_custom_name(bt_id, "Earbuds", "auto")
    dlg.refresh_view(backend.get_snapshot())

    assert len(dlg._dynamic_group_widgets) == 1
    assert len(dlg._preview_slots) == 3
    assert bt_id in dlg._style_buttons

    # Pick BT Badge style and emerald color on dynamic Bluetooth card and apply
    dlg._style_buttons[bt_id]["bt_badge"].setChecked(True)
    dlg._on_icon_tile_selected(bt_id, "bt_badge")
    color_idx = dlg._color_combos[bt_id].findData("emerald_accent")
    dlg._color_combos[bt_id].setCurrentIndex(color_idx)
    dlg._apply_changes(silent=True)

    assert len(applied) == 1
    assert applied[0].bluetooth_icon_style == "bt_badge"
    assert applied[0].bluetooth_color_style == "emerald_accent"
    assert applied[0].endpoint_icon_prefs[bt_id].style == "bt_badge"
    assert not render_endpoint_icon("bluetooth", tray_mode=True, config=applied[0], endpoint_id=bt_id).isNull()

    # Disconnecting removes the dynamic widget cleanly while keeping saved preference in config
    fake_runner.remove_bluetooth_earbuds()
    dlg.refresh_view(backend.get_snapshot())
    assert len(dlg._dynamic_group_widgets) == 0
    assert len(dlg._preview_slots) == 2
    assert bt_id in dlg._working_config.endpoint_icon_prefs

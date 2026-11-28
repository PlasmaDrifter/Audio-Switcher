"""System tray controller and application lifecycle for Headphone Switch."""

from __future__ import annotations

import copy

from PyQt6 import QtCore, QtGui, QtWidgets

from headphone_switch_pkg import APP_NAME
from headphone_switch_pkg.audio import (
    AudioBackend,
    AudioEndpoint,
    AudioSnapshot,
    get_toggle_cycle_ids,
    infer_icon_type,
    match_endpoint,
    resolve_display_name,
    resolve_toggle_target,
    smart_initialize_config,
)
from headphone_switch_pkg.autostart import is_autostart_enabled, set_autostart_enabled
from headphone_switch_pkg.config import AppConfig, load_config, save_config
from headphone_switch_pkg.hotkeys import ACTION_SLOT_A, ACTION_SLOT_B, ACTION_SLOT_C, ACTION_TOGGLE, HotkeyManager
from headphone_switch_pkg.icons import get_app_icon, render_endpoint_icon
from headphone_switch_pkg.ipc import IPCServer
from headphone_switch_pkg.monitor import AudioMonitor
from headphone_switch_pkg.osd import show_switch_feedback
from headphone_switch_pkg.ui.settings_dialog import SettingsDialog


class HeadphoneSwitchTrayApp(QtCore.QObject):
    """Coordinates system tray icon, menu, audio switching, hotkeys, and live monitoring."""

    def __init__(
        self,
        backend: AudioBackend | None = None,
        config: AppConfig | None = None,
        open_settings_on_start: bool = False,
        open_icons_on_start: bool = False,
        parent: QtCore.QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.backend = backend or AudioBackend()
        self.config = config or load_config()
        self.snapshot = self._safe_snapshot()
        self.hotkey_manager = HotkeyManager(self)
        self.monitor = AudioMonitor(parent=self)
        self.ipc_server = IPCServer(self.handle_ipc_command, parent=self)
        self.settings_dialog: SettingsDialog | None = None

        first_run = not self.config.auto_initialized and not self.config.slot_a_id and not self.config.slot_b_id
        if smart_initialize_config(self.config, self.snapshot):
            if (
                first_run
                and self.hotkey_manager.available
                and self.config.hotkeys.toggle_output
                and not self.hotkey_manager.is_available_shortcut(self.config.hotkeys.toggle_output)
            ):
                self.config.hotkeys.toggle_output = ""
            save_config(self.config)

        self.menu = QtWidgets.QMenu()
        self.tray_icon = self._create_tray_icon()
        self._sync_ui()
        self.tray_icon.show()

        self.hotkey_manager.hotkey_triggered.connect(self._on_hotkey_triggered)
        self.hotkey_manager.shortcut_changed_externally.connect(self._on_shortcut_changed_externally)
        self._apply_hotkeys()

        self.monitor.audio_changed.connect(self.refresh_state)
        self.monitor.start()
        self.ipc_server.start()

        if open_icons_on_start:
            QtCore.QTimer.singleShot(100, lambda: self.show_settings(tab_index=2))
        elif open_settings_on_start:
            QtCore.QTimer.singleShot(100, lambda: self.show_settings(tab_index=0))

    def _create_tray_icon(self) -> QtWidgets.QSystemTrayIcon:
        tray = QtWidgets.QSystemTrayIcon(self)
        tray.setContextMenu(self.menu)
        tray.activated.connect(self._on_tray_activated)
        return tray

    def _recreate_tray_icon(self) -> None:
        self.tray_icon.hide()
        self.tray_icon.deleteLater()
        self.tray_icon = self._create_tray_icon()
        self._sync_ui()
        self.tray_icon.show()

    def _safe_snapshot(self) -> AudioSnapshot:
        try:
            return self.backend.get_snapshot()
        except RuntimeError:
            return AudioSnapshot(default_sink="", default_source="", outputs=[], inputs=[])

    def refresh_state(self) -> AudioSnapshot:
        """Re-read audio state from PipeWire/PulseAudio and update tray UI."""
        self.snapshot = self._safe_snapshot()
        self._sync_ui()
        if self.settings_dialog is not None and self.settings_dialog.isVisible():
            self.settings_dialog.refresh_view(self.snapshot)
        return self.snapshot

    def determine_toggle_target(self) -> str | None:
        """Compute which endpoint ID to switch to on toggle."""
        return resolve_toggle_target(self.config, self.snapshot)

    def toggle_primary_output(self) -> tuple[bool, str]:
        """Toggle between Slot A and Slot B outputs."""
        target_id = self.determine_toggle_target()
        if not target_id:
            return False, "No toggle audio outputs configured or available"
        return self.switch_to_endpoint(target_id, show_feedback=True)

    def switch_to_endpoint(self, endpoint_id: str, show_feedback: bool = True) -> tuple[bool, str]:
        """Switch PipeWire/PulseAudio to endpoint_id and update tray/OSD."""
        ok, err = self.backend.switch_endpoint(
            endpoint_id,
            move_streams=self.config.move_active_streams,
            snapshot=self.snapshot,
        )
        if not ok:
            return False, err

        self.refresh_state()
        target_ep = self.snapshot.find(endpoint_id)
        if show_feedback and target_ep is not None:
            alias = self.config.get_alias(target_ep.endpoint_id)
            label = resolve_display_name(self.config, target_ep)
            icon_type = infer_icon_type(target_ep, alias)
            show_switch_feedback(
                label=label,
                icon_type=icon_type,
                muted=target_ep.muted,
                subtitle=target_ep.system_name if label != target_ep.system_name else "",
                use_osd=self.config.show_osd,
                use_notification=self.config.show_notification,
                tray_icon=self.tray_icon,
            )
        return True, ""

    def _sync_ui(self) -> None:
        active = self.snapshot.active_output
        if active is not None:
            alias = self.config.get_alias(active.endpoint_id)
            active_name = resolve_display_name(self.config, active)
            icon_type = infer_icon_type(active, alias)
            self.tray_icon.setIcon(
                render_endpoint_icon(
                    icon_type,
                    muted=active.muted,
                    tray_mode=True,
                    config=self.config,
                    endpoint_id=active.endpoint_id,
                )
            )
        else:
            active_name = "None"
            self.tray_icon.setIcon(get_app_icon())

        cycle_ids = get_toggle_cycle_ids(self.config, self.snapshot)
        next_id = self.determine_toggle_target()
        next_ep = self.snapshot.find(next_id) if next_id else None
        next_name = resolve_display_name(self.config, next_ep) if next_ep is not None else "Unconfigured"

        tooltip_lines = [APP_NAME, f"Active: {active_name}"]
        if active is not None:
            mute_suffix = " (Muted)" if active.muted else ""
            tooltip_lines[1] = f"Active: {active_name} - {active.volume_percent}%{mute_suffix}"
        tooltip_lines.append(f"Next Toggle: {next_name}")
        if len(cycle_ids) >= 3:
            cycle_names: list[str] = []
            for eid in cycle_ids:
                cep = self.snapshot.find(eid)
                if cep is not None:
                    cycle_names.append(resolve_display_name(self.config, cep))
            if cycle_names:
                tooltip_lines.append(f"Cycle: {' -> '.join(cycle_names)}")
        if self.config.hotkeys.toggle_output:
            tooltip_lines.append(f"Hotkey: {self.config.hotkeys.toggle_output}")
        self.tray_icon.setToolTip("\n".join(tooltip_lines))

        self._rebuild_menu(active, next_ep, next_name, cycle_ids)

    def _slot_hotkey_for_endpoint(self, endpoint_id: str) -> str:
        if endpoint_id == self.config.slot_a_id:
            return self.config.hotkeys.slot_a
        if endpoint_id == self.config.slot_b_id:
            return self.config.hotkeys.slot_b
        if endpoint_id == self.config.slot_c_id:
            return self.config.hotkeys.slot_c
        return ""

    def _rebuild_menu(
        self,
        active: AudioEndpoint | None,
        next_ep: AudioEndpoint | None,
        next_name: str,
        cycle_ids: list[str],
    ) -> None:
        self.menu.clear()

        if active is not None:
            active_name = resolve_display_name(self.config, active)
            mute_txt = " [Muted]" if active.muted else ""
            status_act = self.menu.addAction(
                render_endpoint_icon(
                    infer_icon_type(active, self.config.get_alias(active.endpoint_id)),
                    muted=active.muted,
                    config=self.config,
                    endpoint_id=active.endpoint_id,
                ),
                f"Active: {active_name} ({active.volume_percent}%{mute_txt})",
            )
            if status_act is not None:
                status_act.setEnabled(False)

        if next_ep is not None:
            hk_hint = f"  [{self.config.hotkeys.toggle_output}]" if self.config.hotkeys.toggle_output else ""
            toggle_act = self.menu.addAction(
                render_endpoint_icon(
                    infer_icon_type(next_ep, self.config.get_alias(next_ep.endpoint_id)),
                    config=self.config,
                    endpoint_id=next_ep.endpoint_id,
                ),
                f"{next_name}{hk_hint}",
            )
            if toggle_act is not None:
                toggle_act.triggered.connect(lambda: self.toggle_primary_output())

        active_id = active.endpoint_id if active is not None else ""
        next_id = next_ep.endpoint_id if next_ep is not None else ""
        for eid in cycle_ids:
            if eid in (active_id, next_id):
                continue
            extra_ep = self.snapshot.find(eid)
            if extra_ep is None:
                continue
            extra_name = resolve_display_name(self.config, extra_ep)
            slot_hk = self._slot_hotkey_for_endpoint(eid)
            extra_hint = f"  [{slot_hk}]" if slot_hk else ""
            extra_act = self.menu.addAction(
                render_endpoint_icon(
                    infer_icon_type(extra_ep, self.config.get_alias(extra_ep.endpoint_id)),
                    config=self.config,
                    endpoint_id=extra_ep.endpoint_id,
                ),
                f"{extra_name}{extra_hint}",
            )
            if extra_act is not None:
                extra_act.triggered.connect(lambda _chk=False, target=eid: self.switch_to_endpoint(target, show_feedback=True))

        self.menu.addSeparator()

        settings_act = self.menu.addAction(
            QtGui.QIcon.fromTheme("configure", QtGui.QIcon.fromTheme("preferences-system")),
            "Settings...",
        )
        if settings_act is not None:
            settings_act.triggered.connect(lambda: self.show_settings(tab_index=0))

        autostart_act = self.menu.addAction("Start on Login")
        if autostart_act is not None:
            autostart_act.setCheckable(True)
            autostart_act.setChecked(is_autostart_enabled())
            autostart_act.triggered.connect(self._toggle_autostart_from_menu)

        self.menu.addSeparator()
        quit_act = self.menu.addAction(QtGui.QIcon.fromTheme("application-exit"), "Quit")
        if quit_act is not None:
            quit_act.triggered.connect(self.shutdown)

    def _toggle_autostart_from_menu(self, checked: bool) -> None:
        set_autostart_enabled(checked)
        self._sync_ui()

    @QtCore.pyqtSlot(QtWidgets.QSystemTrayIcon.ActivationReason)
    def _on_tray_activated(self, reason: QtWidgets.QSystemTrayIcon.ActivationReason) -> None:
        if reason == QtWidgets.QSystemTrayIcon.ActivationReason.MiddleClick:
            self.show_settings()
            return
        if reason in (
            QtWidgets.QSystemTrayIcon.ActivationReason.Trigger,
            QtWidgets.QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            action = self.config.tray_click_action
            if action == "toggle":
                self.toggle_primary_output()
            elif action == "settings":
                self.show_settings()
            elif action == "menu":
                self.menu.popup(QtGui.QCursor.pos())

    @QtCore.pyqtSlot(str)
    def _on_hotkey_triggered(self, action_name: str) -> None:
        if action_name == ACTION_TOGGLE:
            self.toggle_primary_output()
        elif action_name == ACTION_SLOT_A and self.config.slot_a_id:
            self.switch_to_endpoint(self.config.slot_a_id, show_feedback=True)
        elif action_name == ACTION_SLOT_B and self.config.slot_b_id:
            self.switch_to_endpoint(self.config.slot_b_id, show_feedback=True)
        elif action_name == ACTION_SLOT_C and self.config.slot_c_id:
            self.switch_to_endpoint(self.config.slot_c_id, show_feedback=True)

    @QtCore.pyqtSlot(str, str)
    def _on_shortcut_changed_externally(self, action_key: str, key_str: str) -> None:
        changed = False
        if action_key == ACTION_TOGGLE and self.config.hotkeys.toggle_output != key_str:
            self.config.hotkeys.toggle_output = key_str
            changed = True
        elif action_key == ACTION_SLOT_A and self.config.hotkeys.slot_a != key_str:
            self.config.hotkeys.slot_a = key_str
            changed = True
        elif action_key == ACTION_SLOT_B and self.config.hotkeys.slot_b != key_str:
            self.config.hotkeys.slot_b = key_str
            changed = True
        elif action_key == ACTION_SLOT_C and self.config.hotkeys.slot_c != key_str:
            self.config.hotkeys.slot_c = key_str
            changed = True
        if changed:
            save_config(self.config)
            self._sync_ui()

    def show_settings(self, tab_index: int = 0) -> None:
        """Open or focus the Settings dialog."""
        if self.settings_dialog is not None and self.settings_dialog.isVisible():
            if 0 <= tab_index < self.settings_dialog.tabs.count():
                self.settings_dialog.tabs.setCurrentIndex(tab_index)
            self.settings_dialog.raise_()
            self.settings_dialog.activateWindow()
            return

        self.refresh_state()
        dlg = SettingsDialog(
            config=self.config,
            snapshot=self.snapshot,
            hotkey_manager=self.hotkey_manager,
            on_apply=self._apply_settings,
            on_switch_endpoint=lambda eid: self.switch_to_endpoint(eid, show_feedback=True),
            on_toggle_now=self.toggle_primary_output,
            on_refresh_snapshot=self.refresh_state,
            open_tab=tab_index,
        )
        self.settings_dialog = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _apply_hotkeys(self) -> None:
        errors = self.hotkey_manager.apply_hotkeys(self.config.hotkeys)
        if errors and self.settings_dialog is not None and self.settings_dialog.isVisible():
            msg = "; ".join(f"{k}: {v}" for k, v in errors.items())
            self.settings_dialog.apply_status_lbl.setStyleSheet("color: #f87171;")
            self.settings_dialog.apply_status_lbl.setText(f"Hotkey warning: {msg}")

    def _apply_settings(self, updated_config: AppConfig, _autostart_enabled: bool) -> None:
        old_sort_name = self.config.tray_sort_name
        self.config = copy.deepcopy(updated_config)
        save_config(self.config)
        self._apply_hotkeys()
        if self.config.tray_sort_name != old_sort_name:
            app = QtWidgets.QApplication.instance()
            if isinstance(app, QtWidgets.QApplication):
                tray_identity = self.config.tray_sort_name.strip() or APP_NAME
                app.setApplicationName(tray_identity)
                app.setApplicationDisplayName(tray_identity)
            self._recreate_tray_icon()
            return
        self._sync_ui()

    def handle_ipc_command(self, command: str) -> str:
        """Handle commands arriving over QLocalServer from CLI invocations."""
        cmd = command.strip()
        if cmd == "ping":
            return "ok:pong"
        if cmd == "toggle":
            ok, err = self.toggle_primary_output()
            if not ok:
                return f"err:{err}"
            active = self.snapshot.active_output
            name = resolve_display_name(self.config, active) if active else "Unknown"
            return f"ok:{name}"
        if cmd.startswith("switch:"):
            target = cmd.split(":", 1)[1].strip()
            ep = match_endpoint(self.config, self.snapshot, target)
            if ep is None:
                return f"err:Unknown audio endpoint {target!r}"
            ok, err = self.switch_to_endpoint(ep.endpoint_id, show_feedback=True)
            if not ok:
                return f"err:{err}"
            return f"ok:{resolve_display_name(self.config, ep)}"
        if cmd == "show-settings":
            QtCore.QTimer.singleShot(0, lambda: self.show_settings(tab_index=0))
            return "ok:settings"
        if cmd == "show-icons":
            QtCore.QTimer.singleShot(0, lambda: self.show_settings(tab_index=2))
            return "ok:icons"
        if cmd == "status":
            active = self.snapshot.active_output
            name = resolve_display_name(self.config, active) if active else "None"
            return f"ok:{name}"
        if cmd == "quit":
            QtCore.QTimer.singleShot(0, self.shutdown)
            return "ok:quitting"
        return f"err:Unknown command {cmd!r}"

    def shutdown(self) -> None:
        """Cleanly stop background workers and quit the Qt event loop."""
        self.monitor.stop()
        self.ipc_server.stop()
        self.hotkey_manager.shutdown()
        self.tray_icon.hide()
        app = QtWidgets.QApplication.instance()
        if app is not None:
            app.quit()

"""Settings window for configuring audio source names, toggle pair, hotkeys, and tray icons."""

from __future__ import annotations

import copy
from collections.abc import Callable

from PyQt6 import QtCore, QtGui, QtWidgets

from headphone_switch_pkg import APP_NAME, __version__
from headphone_switch_pkg.audio import (
    AudioEndpoint,
    AudioSnapshot,
    infer_icon_type,
    resolve_display_name,
)
from headphone_switch_pkg.autostart import is_autostart_enabled, set_autostart_enabled
from headphone_switch_pkg.config import AppConfig
from headphone_switch_pkg.hotkeys import (
    ACTION_SLOT_A,
    ACTION_SLOT_B,
    ACTION_SLOT_C,
    ACTION_TOGGLE,
    HotkeyManager,
)
from headphone_switch_pkg.icons import (
    HEADPHONE_ICON_CHOICES,
    SPEAKER_ICON_CHOICES,
    TRAY_COLOR_CHOICES,
    default_style_for_type,
    get_app_icon,
    icon_choices_for_type,
    is_dark_theme,
    render_endpoint_icon,
)
from headphone_switch_pkg.ui.rename_dialog import RenameDialog


class HotkeyRowWidget(QtWidgets.QWidget):
    """Key sequence recorder with full-height clear button and conflict indicator."""

    changed = QtCore.pyqtSignal()

    def __init__(
        self,
        action_key: str,
        initial_sequence: str,
        hotkey_manager: HotkeyManager,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._action_key = action_key
        self._hotkey_manager = hotkey_manager
        self._local_conflict_fn: Callable[[str, str], str | None] | None = None
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        row = QtWidgets.QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        self.seq_edit = QtWidgets.QKeySequenceEdit(QtGui.QKeySequence(initial_sequence))
        self.seq_edit.setMaximumSequenceLength(1)
        self.seq_edit.setMinimumHeight(34)
        self.seq_edit.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        self.seq_edit.keySequenceChanged.connect(self._on_sequence_changed)
        row.addWidget(self.seq_edit, 1)

        self.clear_btn = QtWidgets.QPushButton("Clear")
        self.clear_btn.setMinimumHeight(34)
        self.clear_btn.setMinimumWidth(78)
        self.clear_btn.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
        self.clear_btn.clicked.connect(self.clear)
        row.addWidget(self.clear_btn)
        layout.addLayout(row)

        self.status_label = QtWidgets.QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setMinimumHeight(18)
        layout.addWidget(self.status_label)
        self._update_conflict_label()

    def sequence_text(self) -> str:
        seq = self.seq_edit.keySequence()
        if seq.isEmpty():
            return ""
        return seq.toString(QtGui.QKeySequence.SequenceFormat.PortableText)

    def set_sequence_text(self, text: str) -> None:
        self.seq_edit.setKeySequence(QtGui.QKeySequence(text))
        self._update_conflict_label()

    def clear(self) -> None:
        self.seq_edit.clear()
        self._update_conflict_label()
        self.changed.emit()

    def _on_sequence_changed(self) -> None:
        self._update_conflict_label()
        self.changed.emit()

    def set_local_conflict_checker(self, checker: Callable[[str, str], str | None]) -> None:
        self._local_conflict_fn = checker
        self._update_conflict_label()

    def current_conflict(self) -> str | None:
        """Return conflict description if current shortcut collides globally or locally."""
        text = self.sequence_text()
        if not text:
            return None
        if self._local_conflict_fn is not None:
            local_conflict = self._local_conflict_fn(self._action_key, text)
            if local_conflict:
                return local_conflict
        return self._hotkey_manager.check_conflict(text, ignore_action=self._action_key)

    def refresh_status(self) -> None:
        self._update_conflict_label()

    def _update_conflict_label(self) -> None:
        text = self.sequence_text()
        if not text:
            self.status_label.setText("Not assigned")
            self.status_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
            return
        conflict = self.current_conflict()
        if conflict:
            self.status_label.setText(f"Conflicts with {conflict}")
            self.status_label.setStyleSheet("color: #f87171; font-size: 11px;")
        else:
            self.status_label.setText(f"Active shortcut: {text}")
            self.status_label.setStyleSheet("color: #34d399; font-size: 11px;")


class SettingsDialog(QtWidgets.QDialog):
    """Main configuration window for Headphone Switch."""

    def __init__(
        self,
        config: AppConfig,
        snapshot: AudioSnapshot,
        hotkey_manager: HotkeyManager,
        on_apply: Callable[[AppConfig, bool], None],
        on_switch_endpoint: Callable[[str], tuple[bool, str] | None],
        on_toggle_now: Callable[[], tuple[bool, str] | None],
        on_refresh_snapshot: Callable[[], AudioSnapshot],
        open_tab: int = 0,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._working_config = copy.deepcopy(config)
        self._snapshot = snapshot
        self._hotkey_manager = hotkey_manager
        self._on_apply = on_apply
        self._on_switch_endpoint = on_switch_endpoint
        self._on_toggle_now = on_toggle_now
        self._on_refresh_snapshot = on_refresh_snapshot
        self._initial_autostart = is_autostart_enabled()
        self._endpoint_filter = "sink"

        self.setWindowTitle(f"{APP_NAME} Settings")
        self.setWindowIcon(get_app_icon())
        self.resize(860, 840)
        self.setMinimumSize(740, 560)

        self._build_ui()
        if 0 <= open_tab < self.tabs.count():
            self.tabs.setCurrentIndex(open_tab)
        self.refresh_view(self._snapshot)

    def _build_ui(self) -> None:
        root = QtWidgets.QVBoxLayout(self)
        root.setSpacing(14)
        root.setContentsMargins(16, 16, 16, 16)

        # Header banner
        header = QtWidgets.QHBoxLayout()
        header.setSpacing(12)
        icon_lbl = QtWidgets.QLabel()
        icon_lbl.setPixmap(get_app_icon().pixmap(38, 38))
        header.addWidget(icon_lbl)

        title_col = QtWidgets.QVBoxLayout()
        title_col.setSpacing(2)
        title_lbl = QtWidgets.QLabel(f"{APP_NAME} v{__version__}")
        title_font = title_lbl.font()
        title_font.setPointSize(title_font.pointSize() + 3)
        title_font.setBold(True)
        title_lbl.setFont(title_font)
        self.active_summary_lbl = QtWidgets.QLabel("Active Output: Detecting...")
        self.active_summary_lbl.setStyleSheet("color: #94a3b8;")
        title_col.addWidget(title_lbl)
        title_col.addWidget(self.active_summary_lbl)
        header.addLayout(title_col, 1)

        self.test_toggle_btn = QtWidgets.QPushButton("Switch Now")
        self.test_toggle_btn.setMinimumHeight(34)
        self.test_toggle_btn.setToolTip("Immediately cycle or toggle to the next configured output")
        self.test_toggle_btn.clicked.connect(self._handle_test_toggle)
        header.addWidget(self.test_toggle_btn)
        root.addLayout(header)

        # Tabs (escape '&' as '&&' so Qt renders literal ampersand instead of mnemonic)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.addTab(self._build_sources_tab(), "Audio Sources && Outputs")
        self.tabs.addTab(self._build_hotkeys_tab(), "Hotkeys && Behavior")
        self.tabs.addTab(self._build_icons_tab(), "Tray Icons")
        root.addWidget(self.tabs, 1)

        # Footer buttons
        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(10)
        self.apply_status_lbl = QtWidgets.QLabel("")
        self.apply_status_lbl.setStyleSheet("color: #34d399;")
        btn_row.addWidget(self.apply_status_lbl, 1)

        self.button_box = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Apply
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        for btn in self.button_box.buttons():
            btn.setMinimumHeight(34)
        self.button_box.accepted.connect(self._save_and_close)
        self.button_box.rejected.connect(self.reject)
        apply_btn = self.button_box.button(QtWidgets.QDialogButtonBox.StandardButton.Apply)
        if apply_btn is not None:
            apply_btn.clicked.connect(self._apply_changes)
        btn_row.addWidget(self.button_box)
        root.addLayout(btn_row)

    def _build_sources_tab(self) -> QtWidgets.QWidget:
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        pair_group = QtWidgets.QGroupBox("Quick-Toggle Slots && Cycling (Left-Click and Toggle Hotkey)")
        pair_grid = QtWidgets.QGridLayout(pair_group)
        pair_grid.setContentsMargins(14, 18, 14, 14)
        pair_grid.setHorizontalSpacing(10)
        pair_grid.setVerticalSpacing(8)

        pair_grid.addWidget(QtWidgets.QLabel("Slot A (Primary):"), 0, 0)
        self.slot_a_combo = QtWidgets.QComboBox()
        self.slot_a_combo.setMinimumHeight(32)
        self.slot_a_combo.currentIndexChanged.connect(self._on_slot_combo_changed)
        pair_grid.addWidget(self.slot_a_combo, 0, 1)

        self.swap_slots_btn = QtWidgets.QPushButton("Swap A / B")
        self.swap_slots_btn.setMinimumHeight(32)
        self.swap_slots_btn.clicked.connect(self._swap_slots)
        pair_grid.addWidget(self.swap_slots_btn, 0, 2, 2, 1)

        pair_grid.addWidget(QtWidgets.QLabel("Slot B (Secondary):"), 1, 0)
        self.slot_b_combo = QtWidgets.QComboBox()
        self.slot_b_combo.setMinimumHeight(32)
        self.slot_b_combo.currentIndexChanged.connect(self._on_slot_combo_changed)
        pair_grid.addWidget(self.slot_b_combo, 1, 1)

        pair_grid.addWidget(QtWidgets.QLabel("Slot C (3rd / Bluetooth):"), 2, 0)
        self.slot_c_combo = QtWidgets.QComboBox()
        self.slot_c_combo.setMinimumHeight(32)
        self.slot_c_combo.currentIndexChanged.connect(self._on_slot_combo_changed)
        pair_grid.addWidget(self.slot_c_combo, 2, 1, 1, 2)

        pair_grid.addWidget(QtWidgets.QLabel("Toggle Shortcut Mode:"), 3, 0)
        self.toggle_mode_combo = QtWidgets.QComboBox()
        self.toggle_mode_combo.setMinimumHeight(32)
        self.toggle_mode_combo.addItem(
            "Slots + Connected Bluetooth (Auto-includes Earbuds/Headsets)",
            userData="slots_plus_bluetooth",
        )
        self.toggle_mode_combo.addItem(
            "Configured Quick-Toggle Slots Only (A / B / C)",
            userData="slots",
        )
        self.toggle_mode_combo.addItem(
            "Cycle All Visible Hardware Outputs (BT / USB / HDMI)",
            userData="cycle_hardware",
        )
        mode_idx = self.toggle_mode_combo.findData(self._working_config.toggle_mode)
        self.toggle_mode_combo.setCurrentIndex(max(0, mode_idx))
        self.toggle_mode_combo.currentIndexChanged.connect(self._on_toggle_mode_changed)
        pair_grid.addWidget(self.toggle_mode_combo, 3, 1, 1, 2)

        pair_grid.setColumnStretch(1, 1)
        layout.addWidget(pair_group)

        filter_row = QtWidgets.QHBoxLayout()
        filter_row.setSpacing(12)
        self.kind_outputs_btn = QtWidgets.QRadioButton("Outputs")
        self.kind_outputs_btn.setChecked(True)
        self.kind_inputs_btn = QtWidgets.QRadioButton("Inputs (Mics)")
        self.kind_outputs_btn.toggled.connect(self._on_kind_toggled)
        filter_row.addWidget(self.kind_outputs_btn)
        filter_row.addWidget(self.kind_inputs_btn)
        filter_row.addStretch(1)

        self.show_unavail_chk = QtWidgets.QCheckBox("Show unplugged ports")
        self.show_unavail_chk.setChecked(self._working_config.show_unavailable_ports)
        self.show_unavail_chk.toggled.connect(self._on_show_unavail_toggled)
        filter_row.addWidget(self.show_unavail_chk)

        self.refresh_btn = QtWidgets.QPushButton("Refresh")
        self.refresh_btn.setMinimumHeight(32)
        self.refresh_btn.clicked.connect(self._manual_refresh)
        filter_row.addWidget(self.refresh_btn)
        layout.addLayout(filter_row)

        self.table = QtWidgets.QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Display Name", "System Name", "Device", "Status", "Tray Menu"])
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        v_header = self.table.verticalHeader()
        if v_header is not None:
            v_header.setVisible(False)
            v_header.setDefaultSectionSize(34)
        h_header = self.table.horizontalHeader()
        if h_header is not None:
            h_header.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.Stretch)
            h_header.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
            h_header.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeMode.Stretch)
            h_header.setSectionResizeMode(3, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
            h_header.setSectionResizeMode(4, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._update_table_buttons)
        self.table.cellDoubleClicked.connect(lambda _r, _c: self._rename_selected())
        layout.addWidget(self.table, 1)

        action_row = QtWidgets.QHBoxLayout()
        action_row.setSpacing(8)
        self.rename_btn = QtWidgets.QPushButton("Rename / Icon...")
        self.rename_btn.clicked.connect(self._rename_selected)
        self.reset_name_btn = QtWidgets.QPushButton("Reset Name")
        self.reset_name_btn.clicked.connect(self._reset_selected_name)
        self.activate_btn = QtWidgets.QPushButton("Activate")
        self.activate_btn.clicked.connect(self._activate_selected)
        self.set_a_btn = QtWidgets.QPushButton("Set Slot A")
        self.set_a_btn.clicked.connect(lambda: self._assign_selected_slot("a"))
        self.set_b_btn = QtWidgets.QPushButton("Set Slot B")
        self.set_b_btn.clicked.connect(lambda: self._assign_selected_slot("b"))
        self.set_c_btn = QtWidgets.QPushButton("Set Slot C")
        self.set_c_btn.clicked.connect(lambda: self._assign_selected_slot("c"))
        self.toggle_hide_btn = QtWidgets.QPushButton("Hide / Show")
        self.toggle_hide_btn.clicked.connect(self._toggle_selected_visibility)

        for btn in (
            self.rename_btn,
            self.reset_name_btn,
            self.activate_btn,
            self.set_a_btn,
            self.set_b_btn,
            self.set_c_btn,
            self.toggle_hide_btn,
        ):
            btn.setMinimumHeight(32)
            action_row.addWidget(btn)
        action_row.addStretch(1)
        layout.addLayout(action_row)
        return tab

    @staticmethod
    def _wrap_scroll(inner: QtWidgets.QWidget) -> QtWidgets.QScrollArea:
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setWidget(inner)
        return scroll

    def _build_hotkeys_tab(self) -> QtWidgets.QWidget:
        content = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(content)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)

        hk_group = QtWidgets.QGroupBox("Global Hotkeys")
        hk_grid = QtWidgets.QGridLayout(hk_group)
        hk_grid.setContentsMargins(14, 14, 14, 12)
        hk_grid.setHorizontalSpacing(14)
        hk_grid.setVerticalSpacing(8)

        row_idx = 0
        if not self._hotkey_manager.available:
            warn = QtWidgets.QLabel(
                f"KDE KGlobalAccel unavailable ({self._hotkey_manager.unavailable_reason}). "
                "Bind the CLI command below in your desktop keyboard settings:"
            )
            warn.setWordWrap(True)
            warn.setStyleSheet("color: #fbbf24;")
            hk_grid.addWidget(warn, row_idx, 0, 1, 2)
            row_idx += 1

        self.toggle_hk = HotkeyRowWidget(ACTION_TOGGLE, self._working_config.hotkeys.toggle_output, self._hotkey_manager)
        self.slot_a_hk = HotkeyRowWidget(ACTION_SLOT_A, self._working_config.hotkeys.slot_a, self._hotkey_manager)
        self.slot_b_hk = HotkeyRowWidget(ACTION_SLOT_B, self._working_config.hotkeys.slot_b, self._hotkey_manager)
        self.slot_c_hk = HotkeyRowWidget(ACTION_SLOT_C, self._working_config.hotkeys.slot_c, self._hotkey_manager)
        for hk_widget in (self.toggle_hk, self.slot_a_hk, self.slot_b_hk, self.slot_c_hk):
            hk_widget.set_local_conflict_checker(self._check_local_hotkey_conflict)
            hk_widget.changed.connect(self._refresh_all_hotkey_statuses)

        for label_text, widget in (
            ("Cycle / Toggle Output:", self.toggle_hk),
            ("Direct Switch to Slot A:", self.slot_a_hk),
            ("Direct Switch to Slot B:", self.slot_b_hk),
            ("Direct Switch to Slot C:", self.slot_c_hk),
        ):
            lbl = QtWidgets.QLabel(label_text)
            lbl.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignTop)
            lbl.setContentsMargins(0, 7, 0, 0)
            hk_grid.addWidget(lbl, row_idx, 0)
            hk_grid.addWidget(widget, row_idx, 1)
            row_idx += 1

        cli_lbl = QtWidgets.QLabel("CLI Toggle Command:")
        cli_row = QtWidgets.QHBoxLayout()
        cli_row.setSpacing(8)
        self.cli_edit = QtWidgets.QLineEdit("headphone-switch --toggle")
        self.cli_edit.setReadOnly(True)
        self.cli_edit.setMinimumHeight(34)
        copy_cli_btn = QtWidgets.QPushButton("Copy Command")
        copy_cli_btn.setMinimumHeight(34)
        copy_cli_btn.clicked.connect(self._copy_cli_command)
        cli_row.addWidget(self.cli_edit, 1)
        cli_row.addWidget(copy_cli_btn)
        hk_grid.addWidget(cli_lbl, row_idx, 0)
        hk_grid.addLayout(cli_row, row_idx, 1)
        hk_grid.setColumnStretch(1, 1)
        layout.addWidget(hk_group)

        beh_group = QtWidgets.QGroupBox("Behavior && System Tray")
        beh_grid = QtWidgets.QGridLayout(beh_group)
        beh_grid.setContentsMargins(14, 14, 14, 12)
        beh_grid.setHorizontalSpacing(14)
        beh_grid.setVerticalSpacing(8)

        self.autostart_chk = QtWidgets.QCheckBox("Start automatically on login")
        self.autostart_chk.setChecked(self._initial_autostart)
        beh_grid.addWidget(self.autostart_chk, 0, 0, 1, 2)

        beh_grid.addWidget(QtWidgets.QLabel("Left-Click Tray Icon:"), 1, 0)
        self.tray_click_combo = QtWidgets.QComboBox()
        self.tray_click_combo.setMinimumHeight(34)
        self.tray_click_combo.addItem("Cycle / Toggle Configured Outputs", userData="toggle")
        self.tray_click_combo.addItem("Open Context Menu", userData="menu")
        self.tray_click_combo.addItem("Open Settings Window", userData="settings")
        click_idx = self.tray_click_combo.findData(self._working_config.tray_click_action)
        self.tray_click_combo.setCurrentIndex(max(0, click_idx))
        beh_grid.addWidget(self.tray_click_combo, 1, 1)

        self.osd_chk = QtWidgets.QCheckBox("Show KDE On-Screen Display (OSD) on switch")
        self.osd_chk.setChecked(self._working_config.show_osd)
        beh_grid.addWidget(self.osd_chk, 2, 0, 1, 2)

        self.notif_chk = QtWidgets.QCheckBox("Show desktop notification on switch")
        self.notif_chk.setChecked(self._working_config.show_notification)
        beh_grid.addWidget(self.notif_chk, 3, 0, 1, 2)

        self.move_streams_chk = QtWidgets.QCheckBox("Move playing streams when switching to a different sink")
        self.move_streams_chk.setChecked(self._working_config.move_active_streams)
        beh_grid.addWidget(self.move_streams_chk, 4, 0, 1, 2)

        beh_grid.setColumnStretch(1, 1)
        layout.addWidget(beh_group)
        layout.addStretch(1)
        return self._wrap_scroll(content)

    def _build_icons_tab(self) -> QtWidgets.QWidget:
        content = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(content)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)

        # Live Tray Panel Preview Strip
        preview_group = QtWidgets.QGroupBox("Live System Tray Preview")
        preview_layout = QtWidgets.QHBoxLayout(preview_group)
        preview_layout.setContentsMargins(12, 10, 12, 8)
        preview_layout.setSpacing(14)

        dark = is_dark_theme()
        strip_bg = "#202536" if dark else "#e2e8f0"
        strip_border = "#334155" if dark else "#cbd5e1"
        tray_strip = QtWidgets.QFrame()
        tray_strip.setStyleSheet(
            f"QFrame {{ background-color: {strip_bg}; border: 1px solid {strip_border}; border-radius: 6px; }}"
        )
        self._tray_strip_layout = QtWidgets.QHBoxLayout(tray_strip)
        self._tray_strip_layout.setContentsMargins(14, 5, 14, 5)
        self._tray_strip_layout.setSpacing(12)

        preview_layout.addWidget(tray_strip)
        preview_note = QtWidgets.QLabel(
            "Live preview at 22px tray scale. Connected Bluetooth / USB / HDMI outputs appear here dynamically."
        )
        preview_note.setStyleSheet("color: #94a3b8;")
        preview_note.setWordWrap(True)
        preview_layout.addWidget(preview_note, 1)
        layout.addWidget(preview_group)

        self._style_buttons: dict[str, dict[str, QtWidgets.QToolButton]] = {}
        self._color_combos: dict[str, QtWidgets.QComboBox] = {}
        self._custom_edits: dict[str, QtWidgets.QLineEdit] = {}
        self._custom_containers: dict[str, QtWidgets.QWidget] = {}
        self._dynamic_target_meta: dict[str, tuple[str, str]] = {}
        self._dynamic_group_widgets: list[QtWidgets.QWidget] = []
        self._last_dynamic_sig: list[tuple[str, str, str]] | None = None
        self._last_preview_sig: list[tuple[str, str, str, str]] | None = None
        self._preview_slots: list[tuple[str, str, str, QtWidgets.QLabel]] = []
        self.preview_hp_icon = QtWidgets.QLabel()
        self.preview_spk_icon = QtWidgets.QLabel()

        layout.addWidget(
            self._build_icon_picker_group(
                target="headphones",
                title="Headphones Tray Icon Style",
                choices=HEADPHONE_ICON_CHOICES,
                current_style=self._working_config.headphones_icon_style,
                current_color=self._working_config.headphones_color_style,
                custom_path=self._working_config.custom_headphones_icon_path,
            )
        )
        layout.addWidget(
            self._build_icon_picker_group(
                target="speakers",
                title="Speakers Tray Icon Style",
                choices=SPEAKER_ICON_CHOICES,
                current_style=self._working_config.speakers_icon_style,
                current_color=self._working_config.speakers_color_style,
                custom_path=self._working_config.custom_speakers_icon_path,
            )
        )

        # Dynamically added device icon groups (Bluetooth earbuds, USB headsets, HDMI, etc.)
        self._dynamic_icons_host = QtWidgets.QWidget()
        self._dynamic_icons_layout = QtWidgets.QVBoxLayout(self._dynamic_icons_host)
        self._dynamic_icons_layout.setContentsMargins(0, 0, 0, 0)
        self._dynamic_icons_layout.setSpacing(8)
        self._dynamic_icons_host.setVisible(False)
        layout.addWidget(self._dynamic_icons_host)

        # Backwards-compatible aliases used by existing callers/tests
        self._speaker_style_buttons = self._style_buttons["speakers"]
        self._headphone_style_buttons = self._style_buttons["headphones"]
        self.speaker_color_combo = self._color_combos["speakers"]
        self.headphone_color_combo = self._color_combos["headphones"]
        self.custom_spk_edit = self._custom_edits["speakers"]
        self.custom_hp_edit = self._custom_edits["headphones"]

        # Tray Position / Alphabetical Sort Name
        pos_group = QtWidgets.QGroupBox("Tray Position (KDE Alphabetical Sort Name)")
        pos_grid = QtWidgets.QGridLayout(pos_group)
        pos_grid.setContentsMargins(12, 10, 12, 8)
        pos_grid.setHorizontalSpacing(10)
        pos_grid.setVerticalSpacing(6)
        pos_grid.addWidget(QtWidgets.QLabel("Tray Sort Name:"), 0, 0)

        self.tray_sort_edit = QtWidgets.QLineEdit(self._working_config.tray_sort_name)
        self.tray_sort_edit.setMinimumHeight(32)
        self.tray_sort_edit.setPlaceholderText("e.g. Headphone Switch")
        pos_grid.addWidget(self.tray_sort_edit, 0, 1)

        self.tray_sort_preset_combo = QtWidgets.QComboBox()
        self.tray_sort_preset_combo.setMinimumHeight(32)
        self.tray_sort_preset_combo.setMaximumWidth(260)
        self.tray_sort_preset_combo.addItem("Presets...", userData="")
        self.tray_sort_preset_combo.addItem("Default (Headphone Switch)", userData="Headphone Switch")
        self.tray_sort_preset_combo.addItem("Far Left (000 - Headphone Switch)", userData="000 - Headphone Switch")
        self.tray_sort_preset_combo.addItem("Middle Slot (Jack - Headphone Switch)", userData="Jack - Headphone Switch")
        self.tray_sort_preset_combo.addItem("Far Right (zzz - Headphone Switch)", userData="zzz - Headphone Switch")
        self.tray_sort_preset_combo.currentIndexChanged.connect(self._on_sort_preset_selected)
        pos_grid.addWidget(self.tray_sort_preset_combo, 0, 2)

        pos_hint = QtWidgets.QLabel(
            "KDE Plasma sorts tray icons alphabetically by name (for example, '000 - ...' moves left and 'zzz - ...' moves right)."
        )
        pos_hint.setWordWrap(True)
        pos_hint.setStyleSheet("color: #94a3b8; font-size: 11px;")
        pos_grid.addWidget(pos_hint, 1, 0, 1, 3)
        pos_grid.setColumnStretch(1, 1)
        layout.addWidget(pos_group)

        layout.addStretch(1)
        return self._wrap_scroll(content)

    def _build_icon_picker_group(
        self,
        target: str,
        title: str,
        choices: list[tuple[str, str]],
        current_style: str,
        current_color: str,
        custom_path: str,
    ) -> QtWidgets.QGroupBox:
        group = QtWidgets.QGroupBox(title)
        vbox = QtWidgets.QVBoxLayout(group)
        vbox.setContentsMargins(12, 10, 12, 8)
        vbox.setSpacing(6)

        btn_group = QtWidgets.QButtonGroup(group)
        btn_group.setExclusive(True)
        btn_map: dict[str, QtWidgets.QToolButton] = {}

        tile_row = QtWidgets.QHBoxLayout()
        tile_row.setSpacing(6)
        for style_key, label in choices:
            btn = QtWidgets.QToolButton()
            btn.setCheckable(True)
            btn.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            btn.setText(label)
            btn.setIconSize(QtCore.QSize(24, 24))
            btn.setMinimumSize(76, 50)
            btn.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
            btn.setStyleSheet(
                "QToolButton:checked { border: 1.5px solid #38bdf8; border-radius: 5px; background-color: rgba(56, 189, 248, 0.12); }"
            )
            btn.setChecked(style_key == current_style)
            btn.clicked.connect(lambda _chk=False, t=target, k=style_key: self._on_icon_tile_selected(t, k))
            btn_group.addButton(btn)
            btn_map[style_key] = btn
            tile_row.addWidget(btn)
        vbox.addLayout(tile_row)

        options_row = QtWidgets.QHBoxLayout()
        options_row.setSpacing(10)
        color_lbl = QtWidgets.QLabel("Color:")
        color_lbl.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
        options_row.addWidget(color_lbl)

        color_combo = QtWidgets.QComboBox()
        color_combo.setMinimumHeight(32)
        color_combo.setMinimumWidth(240)
        for color_key, color_label in TRAY_COLOR_CHOICES:
            color_combo.addItem(color_label, userData=color_key)
        c_idx = color_combo.findData(current_color)
        color_combo.setCurrentIndex(max(0, c_idx))
        color_combo.currentIndexChanged.connect(self._on_icon_options_changed)
        options_row.addWidget(color_combo, 1)

        custom_wrap = QtWidgets.QWidget()
        custom_layout = QtWidgets.QHBoxLayout(custom_wrap)
        custom_layout.setContentsMargins(0, 0, 0, 0)
        custom_layout.setSpacing(6)
        custom_edit = QtWidgets.QLineEdit(custom_path)
        custom_edit.setPlaceholderText("Select SVG or PNG icon...")
        custom_edit.setMinimumHeight(32)
        custom_edit.textChanged.connect(self._on_custom_paths_changed)
        browse_btn = QtWidgets.QPushButton("Browse...")
        browse_btn.setMinimumHeight(32)
        browse_btn.clicked.connect(lambda _chk=False, t=target: self._browse_custom_icon(t))
        custom_layout.addWidget(custom_edit, 1)
        custom_layout.addWidget(browse_btn)
        options_row.addWidget(custom_wrap, 2)
        vbox.addLayout(options_row)

        self._style_buttons[target] = btn_map
        self._color_combos[target] = color_combo
        self._custom_edits[target] = custom_edit
        self._custom_containers[target] = custom_wrap
        return group

    def _dynamic_icon_endpoints(self) -> list[tuple[AudioEndpoint, str, str]]:
        slotted_ids = {
            sid
            for sid in (self._working_config.slot_a_id, self._working_config.slot_b_id, self._working_config.slot_c_id)
            if sid
        }
        items: list[tuple[AudioEndpoint, str, str]] = []
        for ep in self._snapshot.outputs:
            if not (ep.available or ep.endpoint_id in slotted_ids):
                continue
            alias = self._working_config.get_alias(ep.endpoint_id)
            if alias.hidden:
                continue
            icon_type = infer_icon_type(ep, alias)
            if icon_type in ("headphones", "speakers", "lineout"):
                continue
            if icon_type == "virtual" and ep.endpoint_id not in slotted_ids:
                continue
            display = resolve_display_name(self._working_config, ep)
            items.append((ep, display, icon_type))
        return items

    def _resolve_target_style(self, target: str) -> tuple[str, str, str, str]:
        """Return (icon_type, style, color_style, custom_path) for base or dynamic target."""
        if target == "headphones":
            return (
                "headphones",
                self._working_config.headphones_icon_style,
                self._working_config.headphones_color_style,
                self._working_config.custom_headphones_icon_path,
            )
        if target == "speakers":
            return (
                "speakers",
                self._working_config.speakers_icon_style,
                self._working_config.speakers_color_style,
                self._working_config.custom_speakers_icon_path,
            )
        icon_type, label_hint = self._dynamic_target_meta.get(target, ("bluetooth", ""))
        pref = self._working_config.get_endpoint_icon_pref(target)
        def_style, def_color = default_style_for_type(icon_type, label_hint)
        if icon_type == "bluetooth":
            def_style = self._working_config.bluetooth_icon_style or def_style
            def_color = self._working_config.bluetooth_color_style or def_color
        if pref is not None:
            return (
                icon_type,
                pref.style or def_style,
                pref.color_style or def_color,
                pref.custom_path,
            )
        bt_custom = self._working_config.custom_bluetooth_icon_path if icon_type == "bluetooth" else ""
        return icon_type, def_style, def_color, bt_custom

    def _update_target_style(
        self,
        target: str,
        *,
        style: str | None = None,
        color_style: str | None = None,
        custom_path: str | None = None,
    ) -> None:
        if target == "headphones":
            if style is not None:
                self._working_config.headphones_icon_style = style
            if color_style is not None:
                self._working_config.headphones_color_style = color_style
            if custom_path is not None:
                self._working_config.custom_headphones_icon_path = custom_path
            return
        if target == "speakers":
            if style is not None:
                self._working_config.speakers_icon_style = style
            if color_style is not None:
                self._working_config.speakers_color_style = color_style
            if custom_path is not None:
                self._working_config.custom_speakers_icon_path = custom_path
            return

        icon_type, cur_style, cur_color, cur_custom = self._resolve_target_style(target)
        new_style = cur_style if style is None else style
        new_color = cur_color if color_style is None else color_style
        new_custom = cur_custom if custom_path is None else custom_path
        self._working_config.set_endpoint_icon_pref(target, new_style, new_color, new_custom)
        if icon_type == "bluetooth":
            self._working_config.bluetooth_icon_style = new_style
            self._working_config.bluetooth_color_style = new_color
            self._working_config.custom_bluetooth_icon_path = new_custom

    def _rebuild_dynamic_icon_sections(self, dynamic_eps: list[tuple[AudioEndpoint, str, str]]) -> None:
        sig = [(ep.endpoint_id, display, icon_type) for ep, display, icon_type in dynamic_eps]
        if sig == self._last_dynamic_sig:
            return

        for widget in self._dynamic_group_widgets:
            self._dynamic_icons_layout.removeWidget(widget)
            widget.setParent(None)
            widget.deleteLater()
        self._dynamic_group_widgets.clear()

        for old_target in list(self._dynamic_target_meta):
            self._style_buttons.pop(old_target, None)
            self._color_combos.pop(old_target, None)
            self._custom_edits.pop(old_target, None)
            self._custom_containers.pop(old_target, None)
        self._dynamic_target_meta.clear()

        cat_labels = {
            "bluetooth": "Bluetooth",
            "usb": "USB",
            "hdmi": "HDMI / DisplayPort",
            "virtual": "Virtual Output",
        }
        for ep, display, icon_type in dynamic_eps:
            self._dynamic_target_meta[ep.endpoint_id] = (icon_type, f"{display} {ep.device_label}")
            _, cur_style, cur_color, cur_custom = self._resolve_target_style(ep.endpoint_id)
            cat_label = cat_labels.get(icon_type, icon_type.title())
            if ep.device_label and ep.device_label.lower() not in display.lower():
                title = f"{display} ({ep.device_label}) - {cat_label} Tray Icon Style"
            else:
                title = f"{display} - {cat_label} Tray Icon Style"
            grp = self._build_icon_picker_group(
                target=ep.endpoint_id,
                title=title,
                choices=icon_choices_for_type(icon_type),
                current_style=cur_style,
                current_color=cur_color,
                custom_path=cur_custom,
            )
            self._dynamic_icons_layout.addWidget(grp)
            self._dynamic_group_widgets.append(grp)

        self._dynamic_icons_host.setVisible(bool(dynamic_eps))
        self._last_dynamic_sig = sig

    def _rebuild_live_preview(self, dynamic_eps: list[tuple[AudioEndpoint, str, str]]) -> None:
        preview_specs: list[tuple[str, str, str, str]] = [
            ("headphones", "headphones", "", "Headphones"),
            ("speakers", "speakers", "", "Speakers"),
        ]
        for ep, display, icon_type in dynamic_eps:
            preview_specs.append((ep.endpoint_id, icon_type, ep.endpoint_id, display))

        if preview_specs == self._last_preview_sig:
            return

        while self._tray_strip_layout.count() > 0:
            item = self._tray_strip_layout.takeAt(0)
            if item is not None:
                widget = item.widget()
                if widget is not None:
                    widget.setParent(None)
                    widget.deleteLater()

        self._preview_slots.clear()
        text_color = "#e2e8f0" if is_dark_theme() else "#1e293b"
        sep_color = "#475569" if is_dark_theme() else "#94a3b8"
        for idx, (target, icon_type, endpoint_id, label_text) in enumerate(preview_specs):
            if idx > 0:
                sep = QtWidgets.QFrame()
                sep.setFrameShape(QtWidgets.QFrame.Shape.VLine)
                sep.setStyleSheet(f"color: {sep_color}; border: none; background: {sep_color}; max-width: 1px;")
                self._tray_strip_layout.addWidget(sep)

            icon_lbl = QtWidgets.QLabel()
            icon_lbl.setFixedSize(24, 24)
            text_lbl = QtWidgets.QLabel(label_text)
            text_lbl.setStyleSheet(f"border: none; color: {text_color};")
            self._tray_strip_layout.addWidget(icon_lbl)
            self._tray_strip_layout.addWidget(text_lbl)
            self._preview_slots.append((target, icon_type, endpoint_id, icon_lbl))

            if target == "headphones":
                self.preview_hp_icon = icon_lbl
            elif target == "speakers":
                self.preview_spk_icon = icon_lbl

        self._last_preview_sig = preview_specs

    def _on_sort_preset_selected(self, index: int) -> None:
        val = self.tray_sort_preset_combo.itemData(index)
        if isinstance(val, str) and val:
            self.tray_sort_edit.setText(val)
        self.tray_sort_preset_combo.setCurrentIndex(0)

    def _browse_custom_icon(self, target: str) -> None:
        icon_type, _, _, _ = self._resolve_target_style(target)
        dialog_subject = "Bluetooth" if target not in ("headphones", "speakers") and icon_type == "bluetooth" else target.title()
        if target in self._dynamic_target_meta:
            ep = self._snapshot.find(target)
            if ep is not None:
                dialog_subject = resolve_display_name(self._working_config, ep)
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            f"Choose Custom {dialog_subject} Tray Icon",
            "",
            "Images (*.svg *.png *.ico *.xpm);;All Files (*)",
        )
        if not file_path:
            return
        edit = self._custom_edits.get(target)
        if edit is not None:
            edit.setText(file_path)
        self._update_target_style(target, style="custom", custom_path=file_path)
        btn_map = self._style_buttons.get(target, {})
        if "custom" in btn_map:
            btn_map["custom"].setChecked(True)
        self._refresh_icon_previews()

    def _on_custom_paths_changed(self) -> None:
        for target, edit in self._custom_edits.items():
            self._update_target_style(target, custom_path=edit.text().strip())
        self._refresh_icon_previews()

    def _on_icon_tile_selected(self, target: str, style_key: str) -> None:
        _, _, _, cur_custom = self._resolve_target_style(target)
        self._update_target_style(target, style=style_key)
        if style_key == "custom" and not cur_custom:
            self._browse_custom_icon(target)
        self._refresh_icon_previews()

    def _on_speaker_style_selected(self, style_key: str) -> None:
        self._on_icon_tile_selected("speakers", style_key)

    def _on_headphone_style_selected(self, style_key: str) -> None:
        self._on_icon_tile_selected("headphones", style_key)

    def _on_icon_options_changed(self) -> None:
        for target, combo in self._color_combos.items():
            color_val = combo.currentData()
            if isinstance(color_val, str):
                self._update_target_style(target, color_style=color_val)
        self._refresh_icon_previews()

    def _refresh_icon_previews(self) -> None:
        for target, btn_map in self._style_buttons.items():
            icon_type, cur_style, cur_color, cur_custom = self._resolve_target_style(target)
            custom_box = self._custom_containers.get(target)
            if custom_box is not None:
                custom_box.setVisible(cur_style == "custom")
            ep_id = target if target not in ("headphones", "speakers") else None
            for key, btn in btn_map.items():
                btn.setIcon(
                    render_endpoint_icon(
                        icon_type,
                        tray_mode=True,
                        config=self._working_config,
                        endpoint_id=ep_id,
                        style_override=key,
                        color_override=cur_color,
                        custom_path_override=cur_custom,
                    )
                )

        for target, icon_type, endpoint_id, icon_lbl in self._preview_slots:
            _, cur_style, cur_color, cur_custom = self._resolve_target_style(target)
            icon = render_endpoint_icon(
                icon_type,
                tray_mode=True,
                config=self._working_config,
                endpoint_id=endpoint_id or None,
                style_override=cur_style,
                color_override=cur_color,
                custom_path_override=cur_custom,
            )
            icon_lbl.setPixmap(icon.pixmap(24, 24))

    def refresh_view(self, snapshot: AudioSnapshot) -> None:
        """Re-populate active banner, slot combos, table rows, and dynamic tray icon controls."""
        self._snapshot = snapshot
        active_out = snapshot.active_output
        if active_out is not None:
            name = resolve_display_name(self._working_config, active_out)
            mute_txt = " [Muted]" if active_out.muted else ""
            self.active_summary_lbl.setText(
                f"Active Output: {name} ({active_out.volume_percent}%{mute_txt}) - {active_out.system_name}"
            )
        else:
            self.active_summary_lbl.setText("Active Output: None detected")

        self._populate_slot_combos()
        self._populate_table()

        dynamic_eps = self._dynamic_icon_endpoints()
        self._rebuild_dynamic_icon_sections(dynamic_eps)
        self._rebuild_live_preview(dynamic_eps)
        self._refresh_icon_previews()

    def _populate_slot_combos(self) -> None:
        outputs = [ep for ep in self._snapshot.outputs if ep.available or self._working_config.show_unavailable_ports]
        for combo, current_id in (
            (self.slot_a_combo, self._working_config.slot_a_id),
            (self.slot_b_combo, self._working_config.slot_b_id),
            (self.slot_c_combo, self._working_config.slot_c_id),
        ):
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("(Not Assigned)", userData="")
            for ep in outputs:
                alias = self._working_config.get_alias(ep.endpoint_id)
                display = resolve_display_name(self._working_config, ep)
                icon = render_endpoint_icon(
                    infer_icon_type(ep, alias),
                    muted=ep.muted,
                    config=self._working_config,
                    endpoint_id=ep.endpoint_id,
                )
                label = f"{display} ({ep.system_name})" if display != ep.system_name else f"{display} - {ep.device_label}"
                combo.addItem(icon, label, userData=ep.endpoint_id)
            idx = combo.findData(current_id)
            combo.setCurrentIndex(max(0, idx))
            combo.blockSignals(False)

    def _visible_endpoints(self) -> list[AudioEndpoint]:
        pool = self._snapshot.outputs if self._endpoint_filter == "sink" else self._snapshot.inputs
        if self._working_config.show_unavailable_ports:
            return list(pool)
        return [ep for ep in pool if ep.available]

    def _populate_table(self) -> None:
        selected_id = self._selected_endpoint_id()
        endpoints = self._visible_endpoints()
        self.table.setRowCount(len(endpoints))

        for row_idx, ep in enumerate(endpoints):
            alias = self._working_config.get_alias(ep.endpoint_id)
            display = resolve_display_name(self._working_config, ep)
            icon_type = infer_icon_type(ep, alias)

            slot_tags: list[str] = []
            if ep.endpoint_id == self._working_config.slot_a_id:
                slot_tags.append("Slot A")
            if ep.endpoint_id == self._working_config.slot_b_id:
                slot_tags.append("Slot B")
            if ep.endpoint_id == self._working_config.slot_c_id:
                slot_tags.append("Slot C")
            tag_suffix = f"  [{' / '.join(slot_tags)}]" if slot_tags else ""

            name_item = QtWidgets.QTableWidgetItem(
                render_endpoint_icon(icon_type, muted=ep.muted, config=self._working_config, endpoint_id=ep.endpoint_id),
                f"{display}{tag_suffix}",
            )
            name_item.setData(QtCore.Qt.ItemDataRole.UserRole, ep.endpoint_id)
            if ep.active:
                font = name_item.font()
                font.setBold(True)
                name_item.setFont(font)

            sys_item = QtWidgets.QTableWidgetItem(ep.system_name)
            dev_item = QtWidgets.QTableWidgetItem(ep.device_label)

            if ep.active:
                status_text = f"Active ({ep.volume_percent}%)"
            elif ep.available:
                status_text = "Available"
            else:
                status_text = "Unplugged"
            status_item = QtWidgets.QTableWidgetItem(status_text)

            menu_item = QtWidgets.QTableWidgetItem("Hidden" if alias.hidden else "Visible")

            self.table.setItem(row_idx, 0, name_item)
            self.table.setItem(row_idx, 1, sys_item)
            self.table.setItem(row_idx, 2, dev_item)
            self.table.setItem(row_idx, 3, status_item)
            self.table.setItem(row_idx, 4, menu_item)

            if ep.endpoint_id == selected_id:
                self.table.selectRow(row_idx)

        if self.table.currentRow() < 0 and endpoints:
            active_row = next((i for i, ep in enumerate(endpoints) if ep.active), 0)
            self.table.selectRow(active_row)

        self._update_table_buttons()

    def _selected_endpoint_id(self) -> str | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        if item is None:
            return None
        val = item.data(QtCore.Qt.ItemDataRole.UserRole)
        return str(val) if isinstance(val, str) else None

    def _selected_endpoint(self) -> AudioEndpoint | None:
        eid = self._selected_endpoint_id()
        return self._snapshot.find(eid) if eid else None

    def _update_table_buttons(self) -> None:
        ep = self._selected_endpoint()
        has_sel = ep is not None
        is_output = ep is not None and ep.kind == "sink"
        for btn in (self.rename_btn, self.reset_name_btn, self.activate_btn, self.toggle_hide_btn):
            btn.setEnabled(has_sel)
        self.set_a_btn.setEnabled(is_output)
        self.set_b_btn.setEnabled(is_output)
        self.set_c_btn.setEnabled(is_output)
        if ep is not None:
            alias = self._working_config.get_alias(ep.endpoint_id)
            self.toggle_hide_btn.setText("Show in Menu" if alias.hidden else "Hide from Menu")

    def _on_kind_toggled(self) -> None:
        self._endpoint_filter = "sink" if self.kind_outputs_btn.isChecked() else "source"
        self._populate_table()

    def _on_show_unavail_toggled(self, checked: bool) -> None:
        self._working_config.show_unavailable_ports = checked
        self.refresh_view(self._snapshot)

    def _on_toggle_mode_changed(self) -> None:
        mode_data = self.toggle_mode_combo.currentData()
        if isinstance(mode_data, str) and mode_data:
            self._working_config.toggle_mode = mode_data

    def _on_slot_combo_changed(self) -> None:
        a_data = self.slot_a_combo.currentData()
        b_data = self.slot_b_combo.currentData()
        c_data = self.slot_c_combo.currentData()
        self._working_config.slot_a_id = str(a_data) if isinstance(a_data, str) else ""
        self._working_config.slot_b_id = str(b_data) if isinstance(b_data, str) else ""
        self._working_config.slot_c_id = str(c_data) if isinstance(c_data, str) else ""
        self._populate_table()
        dynamic_eps = self._dynamic_icon_endpoints()
        self._rebuild_dynamic_icon_sections(dynamic_eps)
        self._rebuild_live_preview(dynamic_eps)
        self._refresh_icon_previews()

    def _swap_slots(self) -> None:
        self._working_config.slot_a_id, self._working_config.slot_b_id = (
            self._working_config.slot_b_id,
            self._working_config.slot_a_id,
        )
        self.refresh_view(self._snapshot)

    def _assign_selected_slot(self, slot: str) -> None:
        ep = self._selected_endpoint()
        if ep is None or ep.kind != "sink":
            return
        if slot == "a":
            self._working_config.slot_a_id = ep.endpoint_id
        elif slot == "b":
            self._working_config.slot_b_id = ep.endpoint_id
        else:
            self._working_config.slot_c_id = ep.endpoint_id
        self.refresh_view(self._snapshot)

    def _rename_selected(self) -> None:
        ep = self._selected_endpoint()
        if ep is None:
            return
        alias = self._working_config.get_alias(ep.endpoint_id)
        dlg = RenameDialog(ep, alias, parent=self)
        if dlg.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            updated = dlg.result_alias()
            self._working_config.set_custom_name(ep.endpoint_id, updated.custom_name, updated.icon_type)
            self._working_config.set_hidden(ep.endpoint_id, updated.hidden)
            self.refresh_view(self._snapshot)

    def _reset_selected_name(self) -> None:
        ep = self._selected_endpoint()
        if ep is None:
            return
        self._working_config.set_custom_name(ep.endpoint_id, "", "auto")
        self.refresh_view(self._snapshot)

    def _toggle_selected_visibility(self) -> None:
        ep = self._selected_endpoint()
        if ep is None:
            return
        alias = self._working_config.get_alias(ep.endpoint_id)
        self._working_config.set_hidden(ep.endpoint_id, not alias.hidden)
        self.refresh_view(self._snapshot)

    def _activate_selected(self) -> None:
        ep = self._selected_endpoint()
        if ep is None:
            return
        self._on_switch_endpoint(ep.endpoint_id)
        self._manual_refresh()

    def _handle_test_toggle(self) -> None:
        self._apply_changes(silent=True)
        self._on_toggle_now()
        self._manual_refresh()

    def _manual_refresh(self) -> None:
        snap = self._on_refresh_snapshot()
        self.refresh_view(snap)

    def _copy_cli_command(self) -> None:
        clipboard = QtWidgets.QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.cli_edit.text())
            self.apply_status_lbl.setText("Copied CLI command to clipboard.")

    def _collect_form_into_config(self) -> AppConfig:
        for target, combo in self._color_combos.items():
            color_val = combo.currentData()
            edit = self._custom_edits.get(target)
            path_val = edit.text().strip() if edit is not None else None
            self._update_target_style(
                target,
                color_style=color_val if isinstance(color_val, str) else None,
                custom_path=path_val,
            )

        cfg = copy.deepcopy(self._working_config)
        cfg.hotkeys.toggle_output = self.toggle_hk.sequence_text()
        cfg.hotkeys.slot_a = self.slot_a_hk.sequence_text()
        cfg.hotkeys.slot_b = self.slot_b_hk.sequence_text()
        cfg.hotkeys.slot_c = self.slot_c_hk.sequence_text()
        mode_data = self.toggle_mode_combo.currentData()
        if isinstance(mode_data, str) and mode_data:
            cfg.toggle_mode = mode_data
        cfg.show_osd = self.osd_chk.isChecked()
        cfg.show_notification = self.notif_chk.isChecked()
        cfg.move_active_streams = self.move_streams_chk.isChecked()
        cfg.show_unavailable_ports = self.show_unavail_chk.isChecked()
        click_data = self.tray_click_combo.currentData()
        cfg.tray_click_action = str(click_data) if isinstance(click_data, str) else "toggle"
        cfg.tray_sort_name = self.tray_sort_edit.text().strip() or APP_NAME
        return cfg

    def _check_local_hotkey_conflict(self, action_key: str, seq_text: str) -> str | None:
        normalized = seq_text.strip().lower()
        if not normalized:
            return None
        peers = (
            (ACTION_TOGGLE, "Cycle / Toggle Output", self.toggle_hk),
            (ACTION_SLOT_A, "Direct Switch to Slot A", self.slot_a_hk),
            (ACTION_SLOT_B, "Direct Switch to Slot B", self.slot_b_hk),
            (ACTION_SLOT_C, "Direct Switch to Slot C", self.slot_c_hk),
        )
        for peer_key, peer_label, peer_widget in peers:
            if peer_key == action_key:
                continue
            if peer_widget.sequence_text().strip().lower() == normalized:
                return f"Headphone Switch: {peer_label}"
        return None

    def _refresh_all_hotkey_statuses(self) -> None:
        for hk_widget in (self.toggle_hk, self.slot_a_hk, self.slot_b_hk, self.slot_c_hk):
            hk_widget.refresh_status()

    def _collect_hotkey_conflicts(self) -> list[str]:
        conflicts: list[str] = []
        rows = (
            ("Cycle / Toggle Output", self.toggle_hk),
            ("Direct Switch to Slot A", self.slot_a_hk),
            ("Direct Switch to Slot B", self.slot_b_hk),
            ("Direct Switch to Slot C", self.slot_c_hk),
        )
        for label, hk_widget in rows:
            conflict = hk_widget.current_conflict()
            if conflict:
                conflicts.append(f"{label} ({hk_widget.sequence_text()}) conflicts with {conflict}")
        return conflicts

    def _apply_changes(self, _checked: bool = False, silent: bool = False) -> bool:
        if not silent:
            conflicts = self._collect_hotkey_conflicts()
            if conflicts:
                choice = QtWidgets.QMessageBox.warning(
                    self,
                    "Shortcut Conflict Detected",
                    "One or more shortcuts conflict with existing bindings:\n\n"
                    + "\n".join(f"- {item}" for item in conflicts)
                    + "\n\nApply anyway?",
                    QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                    QtWidgets.QMessageBox.StandardButton.No,
                )
                if choice != QtWidgets.QMessageBox.StandardButton.Yes:
                    return False

        updated = self._collect_form_into_config()
        want_autostart = self.autostart_chk.isChecked()
        set_autostart_enabled(want_autostart)
        self._working_config = copy.deepcopy(updated)
        self.apply_status_lbl.setStyleSheet("color: #34d399;")
        self._on_apply(updated, want_autostart)
        self.refresh_view(self._snapshot)
        if not silent and not self.apply_status_lbl.text().startswith("Hotkey warning:"):
            self.apply_status_lbl.setText("Settings saved and applied.")
        return True

    def _save_and_close(self) -> None:
        conflicts = self._collect_hotkey_conflicts()
        if conflicts:
            choice = QtWidgets.QMessageBox.warning(
                self,
                "Shortcut Conflict Detected",
                "One or more shortcuts conflict with existing bindings:\n\n"
                + "\n".join(f"- {item}" for item in conflicts)
                + "\n\nSave anyway?",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                QtWidgets.QMessageBox.StandardButton.No,
            )
            if choice != QtWidgets.QMessageBox.StandardButton.Yes:
                return
        if self._apply_changes(silent=True):
            self.accept()

"""Dialog for renaming an audio output or input source and choosing its icon."""

from __future__ import annotations

from PyQt6 import QtCore, QtWidgets

from headphone_switch_pkg.audio import AudioEndpoint
from headphone_switch_pkg.config import EndpointAlias
from headphone_switch_pkg.icons import ICON_CHOICES, get_app_icon, render_endpoint_icon


class RenameDialog(QtWidgets.QDialog):
    """Modal dialog to customize an audio endpoint's display name, icon, and menu visibility."""

    def __init__(
        self,
        endpoint: AudioEndpoint,
        alias: EndpointAlias,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._endpoint = endpoint
        self.setWindowTitle(f"Rename Audio Source - {endpoint.system_name}")
        self.setWindowIcon(get_app_icon())
        self.setMinimumWidth(430)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setSpacing(12)

        info_box = QtWidgets.QGroupBox("System Audio Endpoint")
        info_layout = QtWidgets.QFormLayout(info_box)
        info_layout.setSpacing(6)

        kind_label = "Output (Sink)" if endpoint.kind == "sink" else "Input (Source)"
        info_layout.addRow("Type:", QtWidgets.QLabel(kind_label))
        info_layout.addRow("System Name:", QtWidgets.QLabel(endpoint.system_name))
        info_layout.addRow("Device:", QtWidgets.QLabel(endpoint.device_label))
        id_label = QtWidgets.QLabel(endpoint.endpoint_id)
        id_label.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        id_label.setWordWrap(True)
        info_layout.addRow("Identifier:", id_label)
        layout.addWidget(info_box)

        edit_form = QtWidgets.QFormLayout()
        edit_form.setSpacing(10)

        name_row = QtWidgets.QHBoxLayout()
        self.name_edit = QtWidgets.QLineEdit(alias.custom_name)
        self.name_edit.setPlaceholderText(f"Default: {endpoint.system_name}")
        self.name_edit.selectAll()
        self.reset_name_btn = QtWidgets.QPushButton("Reset")
        self.reset_name_btn.setToolTip("Clear custom name and revert to system label")
        self.reset_name_btn.clicked.connect(self._reset_name)
        name_row.addWidget(self.name_edit, 1)
        name_row.addWidget(self.reset_name_btn)
        edit_form.addRow("Custom Name:", name_row)

        self.icon_combo = QtWidgets.QComboBox()
        for key, label in ICON_CHOICES:
            icon = render_endpoint_icon("headphones" if key == "auto" else key)
            self.icon_combo.addItem(icon, label, userData=key)
        idx = self.icon_combo.findData(alias.icon_type)
        self.icon_combo.setCurrentIndex(max(0, idx))
        edit_form.addRow("Icon:", self.icon_combo)

        self.hidden_checkbox = QtWidgets.QCheckBox("Hide from quick tray menu")
        self.hidden_checkbox.setChecked(alias.hidden)
        edit_form.addRow("", self.hidden_checkbox)

        layout.addLayout(edit_form)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.name_edit.setFocus()

    def _reset_name(self) -> None:
        self.name_edit.clear()
        self.icon_combo.setCurrentIndex(0)

    def result_alias(self) -> EndpointAlias:
        """Return the edited EndpointAlias values."""
        icon_data = self.icon_combo.currentData()
        icon_type = str(icon_data) if isinstance(icon_data, str) else "auto"
        return EndpointAlias(
            custom_name=self.name_edit.text().strip(),
            icon_type=icon_type,
            hidden=self.hidden_checkbox.isChecked(),
        )

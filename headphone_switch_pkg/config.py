"""Configuration persistence and endpoint aliasing for Headphone Switch."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from headphone_switch_pkg import APP_ID


def get_config_dir() -> Path:
    """Return the XDG-compliant configuration directory."""
    xdg_config = os.environ.get("XDG_CONFIG_HOME", "").strip()
    base = Path(xdg_config).expanduser() if xdg_config else Path.home() / ".config"
    return base / APP_ID


def get_config_path() -> Path:
    """Return the path to the JSON configuration file."""
    return get_config_dir() / "config.json"


VALID_ICON_TYPES = (
    "auto",
    "headphones",
    "speakers",
    "lineout",
    "hdmi",
    "bluetooth",
    "usb",
    "mic",
    "virtual",
)

VALID_TRAY_ACTIONS = ("toggle", "menu", "settings")

VALID_TOGGLE_MODES = ("slots_plus_bluetooth", "slots", "cycle_hardware")

VALID_SPEAKER_ICON_STYLES = (
    "stereo_bold",
    "studio_monitor",
    "desk_pod",
    "soundbar",
    "boombox",
    "speaker_waves",
    "theme",
    "custom",
)
VALID_HEADPHONE_ICON_STYLES = (
    "classic",
    "studio_cans",
    "headset_mic",
    "earbuds",
    "open_back",
    "sleek_arc",
    "theme",
    "custom",
)
VALID_BLUETOOTH_ICON_STYLES = (
    "earbuds",
    "headset_mic",
    "classic",
    "bt_badge",
    "desk_pod",
    "theme",
    "custom",
)
VALID_USB_ICON_STYLES = (
    "usb_plug",
    "headset_mic",
    "classic",
    "desk_pod",
    "theme",
    "custom",
)
VALID_HDMI_ICON_STYLES = (
    "display",
    "soundbar",
    "theme",
    "custom",
)
VALID_TRAY_COLOR_STYLES = ("monochrome", "blue_accent", "emerald_accent")


@dataclass
class TrayIconPref:
    """Per-endpoint tray icon style, color scheme, and optional custom image path."""

    style: str = ""
    color_style: str = "blue_accent"
    custom_path: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TrayIconPref:
        color = str(data.get("color_style", "blue_accent")).strip().lower()
        if color not in VALID_TRAY_COLOR_STYLES:
            color = "blue_accent"
        return cls(
            style=str(data.get("style", "")).strip().lower(),
            color_style=color,
            custom_path=str(data.get("custom_path", "")).strip(),
        )


@dataclass
class EndpointAlias:
    """User-configured display name, icon override, and menu visibility for an audio endpoint."""

    custom_name: str = ""
    icon_type: str = "auto"
    hidden: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EndpointAlias:
        icon = str(data.get("icon_type", "auto")).strip().lower()
        if icon not in VALID_ICON_TYPES:
            icon = "auto"
        return cls(
            custom_name=str(data.get("custom_name", "")).strip(),
            icon_type=icon,
            hidden=bool(data.get("hidden", False)),
        )


@dataclass
class HotkeysConfig:
    """Global shortcut strings in Qt key sequence format."""

    toggle_output: str = "Ctrl+Alt+H"
    slot_a: str = ""
    slot_b: str = ""
    slot_c: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> HotkeysConfig:
        return cls(
            toggle_output=str(data.get("toggle_output", "Ctrl+Alt+H")).strip(),
            slot_a=str(data.get("slot_a", "")).strip(),
            slot_b=str(data.get("slot_b", "")).strip(),
            slot_c=str(data.get("slot_c", "")).strip(),
        )


@dataclass
class AppConfig:
    """Top-level persistent application configuration."""

    slot_a_id: str = ""
    slot_b_id: str = ""
    slot_c_id: str = ""
    toggle_mode: str = "slots_plus_bluetooth"
    aliases: dict[str, EndpointAlias] = field(default_factory=dict)
    hotkeys: HotkeysConfig = field(default_factory=HotkeysConfig)
    show_osd: bool = True
    show_notification: bool = False
    move_active_streams: bool = True
    show_unavailable_ports: bool = False
    tray_click_action: str = "toggle"
    tray_sort_name: str = "Headphone Switch"
    headphones_icon_style: str = "classic"
    headphones_color_style: str = "blue_accent"
    speakers_icon_style: str = "stereo_bold"
    speakers_color_style: str = "monochrome"
    bluetooth_icon_style: str = "earbuds"
    bluetooth_color_style: str = "blue_accent"
    custom_headphones_icon_path: str = ""
    custom_speakers_icon_path: str = ""
    custom_bluetooth_icon_path: str = ""
    endpoint_icon_prefs: dict[str, TrayIconPref] = field(default_factory=dict)
    auto_initialized: bool = False

    def get_alias(self, endpoint_id: str) -> EndpointAlias:
        """Return existing alias or a fresh default EndpointAlias without mutating state."""
        return self.aliases.get(endpoint_id, EndpointAlias())

    def get_endpoint_icon_pref(self, endpoint_id: str) -> TrayIconPref | None:
        """Return saved per-endpoint tray icon preference if customized."""
        return self.endpoint_icon_prefs.get(endpoint_id)

    def set_endpoint_icon_pref(
        self,
        endpoint_id: str,
        style: str,
        color_style: str,
        custom_path: str = "",
    ) -> None:
        """Store a per-endpoint tray icon style preference."""
        cleaned_color = color_style if color_style in VALID_TRAY_COLOR_STYLES else "blue_accent"
        self.endpoint_icon_prefs[endpoint_id] = TrayIconPref(
            style=style.strip().lower(),
            color_style=cleaned_color,
            custom_path=custom_path.strip(),
        )

    def set_custom_name(self, endpoint_id: str, custom_name: str, icon_type: str | None = None) -> None:
        """Update or clear a custom friendly name and optional icon type for an endpoint."""
        existing = self.aliases.get(endpoint_id, EndpointAlias())
        cleaned = custom_name.strip()
        resolved_icon = existing.icon_type
        if icon_type is not None and icon_type in VALID_ICON_TYPES:
            resolved_icon = icon_type

        if not cleaned and resolved_icon == "auto" and not existing.hidden:
            self.aliases.pop(endpoint_id, None)
            return

        self.aliases[endpoint_id] = EndpointAlias(
            custom_name=cleaned,
            icon_type=resolved_icon,
            hidden=existing.hidden,
        )

    def set_hidden(self, endpoint_id: str, hidden: bool) -> None:
        """Set whether an endpoint is hidden from the main tray menu."""
        existing = self.aliases.get(endpoint_id, EndpointAlias())
        if not hidden and not existing.custom_name and existing.icon_type == "auto":
            self.aliases.pop(endpoint_id, None)
            return
        self.aliases[endpoint_id] = EndpointAlias(
            custom_name=existing.custom_name,
            icon_type=existing.icon_type,
            hidden=hidden,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize configuration to a JSON-compatible dictionary."""
        return {
            "slot_a_id": self.slot_a_id,
            "slot_b_id": self.slot_b_id,
            "slot_c_id": self.slot_c_id,
            "toggle_mode": self.toggle_mode,
            "aliases": {eid: asdict(alias) for eid, alias in self.aliases.items()},
            "hotkeys": asdict(self.hotkeys),
            "show_osd": self.show_osd,
            "show_notification": self.show_notification,
            "move_active_streams": self.move_active_streams,
            "show_unavailable_ports": self.show_unavailable_ports,
            "tray_click_action": self.tray_click_action,
            "tray_sort_name": self.tray_sort_name,
            "headphones_icon_style": self.headphones_icon_style,
            "headphones_color_style": self.headphones_color_style,
            "speakers_icon_style": self.speakers_icon_style,
            "speakers_color_style": self.speakers_color_style,
            "bluetooth_icon_style": self.bluetooth_icon_style,
            "bluetooth_color_style": self.bluetooth_color_style,
            "custom_headphones_icon_path": self.custom_headphones_icon_path,
            "custom_speakers_icon_path": self.custom_speakers_icon_path,
            "custom_bluetooth_icon_path": self.custom_bluetooth_icon_path,
            "endpoint_icon_prefs": {eid: asdict(pref) for eid, pref in self.endpoint_icon_prefs.items()},
            "auto_initialized": self.auto_initialized,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppConfig:
        raw_aliases = data.get("aliases", {})
        aliases: dict[str, EndpointAlias] = {}
        if isinstance(raw_aliases, dict):
            for eid, val in raw_aliases.items():
                if isinstance(eid, str) and isinstance(val, dict):
                    aliases[eid] = EndpointAlias.from_dict(val)

        raw_icon_prefs = data.get("endpoint_icon_prefs", {})
        icon_prefs: dict[str, TrayIconPref] = {}
        if isinstance(raw_icon_prefs, dict):
            for eid, val in raw_icon_prefs.items():
                if isinstance(eid, str) and isinstance(val, dict):
                    icon_prefs[eid] = TrayIconPref.from_dict(val)

        raw_hotkeys = data.get("hotkeys", {})
        hotkeys = HotkeysConfig.from_dict(raw_hotkeys) if isinstance(raw_hotkeys, dict) else HotkeysConfig()

        tray_action = str(data.get("tray_click_action", "toggle")).strip().lower()
        if tray_action not in VALID_TRAY_ACTIONS:
            tray_action = "toggle"

        toggle_mode = str(data.get("toggle_mode", "slots_plus_bluetooth")).strip().lower()
        if toggle_mode not in VALID_TOGGLE_MODES:
            toggle_mode = "slots_plus_bluetooth"

        hp_style = str(data.get("headphones_icon_style", "classic")).strip().lower()
        hp_color = str(data.get("headphones_color_style", "blue_accent")).strip().lower()
        if hp_style == "monochrome":
            hp_style = "classic"
            if "headphones_color_style" not in data:
                hp_color = "monochrome"
        if hp_style not in VALID_HEADPHONE_ICON_STYLES:
            hp_style = "classic"
        if hp_color not in VALID_TRAY_COLOR_STYLES:
            hp_color = "blue_accent"

        spk_style = str(data.get("speakers_icon_style", "stereo_bold")).strip().lower()
        if spk_style not in VALID_SPEAKER_ICON_STYLES:
            spk_style = "stereo_bold"

        spk_color = str(data.get("speakers_color_style", "monochrome")).strip().lower()
        if spk_color not in VALID_TRAY_COLOR_STYLES:
            spk_color = "monochrome"

        bt_style = str(data.get("bluetooth_icon_style", "earbuds")).strip().lower()
        if bt_style not in VALID_BLUETOOTH_ICON_STYLES:
            bt_style = "earbuds"

        bt_color = str(data.get("bluetooth_color_style", "blue_accent")).strip().lower()
        if bt_color not in VALID_TRAY_COLOR_STYLES:
            bt_color = "blue_accent"

        return cls(
            slot_a_id=str(data.get("slot_a_id", "")).strip(),
            slot_b_id=str(data.get("slot_b_id", "")).strip(),
            slot_c_id=str(data.get("slot_c_id", "")).strip(),
            toggle_mode=toggle_mode,
            aliases=aliases,
            hotkeys=hotkeys,
            show_osd=bool(data.get("show_osd", True)),
            show_notification=bool(data.get("show_notification", False)),
            move_active_streams=bool(data.get("move_active_streams", True)),
            show_unavailable_ports=bool(data.get("show_unavailable_ports", False)),
            tray_click_action=tray_action,
            tray_sort_name=str(data.get("tray_sort_name", "Headphone Switch")).strip() or "Headphone Switch",
            headphones_icon_style=hp_style,
            headphones_color_style=hp_color,
            speakers_icon_style=spk_style,
            speakers_color_style=spk_color,
            bluetooth_icon_style=bt_style,
            bluetooth_color_style=bt_color,
            custom_headphones_icon_path=str(data.get("custom_headphones_icon_path", "")).strip(),
            custom_speakers_icon_path=str(data.get("custom_speakers_icon_path", "")).strip(),
            custom_bluetooth_icon_path=str(data.get("custom_bluetooth_icon_path", "")).strip(),
            endpoint_icon_prefs=icon_prefs,
            auto_initialized=bool(data.get("auto_initialized", False)),
        )


def load_config(path: Path | None = None) -> AppConfig:
    """Load configuration from disk, returning defaults if missing or invalid."""
    cfg_path = path or get_config_path()
    if not cfg_path.is_file():
        return AppConfig()
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return AppConfig.from_dict(raw)
    except (OSError, ValueError):
        pass
    return AppConfig()


def save_config(config: AppConfig, path: Path | None = None) -> None:
    """Atomically write configuration to disk."""
    cfg_path = path or get_config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = cfg_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(config.to_dict(), indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(cfg_path)

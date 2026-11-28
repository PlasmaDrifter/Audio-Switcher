"""Tests for configuration loading, saving, aliasing, and XDG directories."""

from __future__ import annotations

from pathlib import Path

from headphone_switch_pkg.config import (
    AppConfig,
    EndpointAlias,
    HotkeysConfig,
    TrayIconPref,
    get_config_dir,
    load_config,
    save_config,
)


def test_xdg_config_dir_respects_env(monkeypatch, tmp_path: Path) -> None:
    custom_cfg = tmp_path / "custom_xdg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(custom_cfg))
    assert get_config_dir() == custom_cfg / "headphone-switch"


def test_load_missing_and_corrupt_config_returns_defaults(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.json"
    cfg = load_config(missing)
    assert cfg.slot_a_id == ""
    assert cfg.hotkeys.toggle_output == "Ctrl+Alt+H"
    assert cfg.tray_sort_name == "Headphone Switch"

    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{not valid json", encoding="utf-8")
    cfg_corrupt = load_config(corrupt)
    assert cfg_corrupt.show_osd is True


def test_save_and_reload_roundtrip(tmp_path: Path) -> None:
    cfg_path = tmp_path / "sub" / "config.json"
    bt_id = "sink::bluez_output.58_FC_C6_9C_8A_2F.1::headset-output"
    cfg = AppConfig(
        slot_a_id="sink::card::analog-output-lineout",
        slot_b_id="sink::card::analog-output-headphones",
        slot_c_id=bt_id,
        toggle_mode="cycle_hardware",
        aliases={
            "sink::card::analog-output-lineout": EndpointAlias(
                custom_name="Headphones",
                icon_type="headphones",
                hidden=False,
            ),
            "sink::sunshine-stream": EndpointAlias(
                custom_name="Remote Stream",
                icon_type="virtual",
                hidden=True,
            ),
        },
        hotkeys=HotkeysConfig(toggle_output="Meta+Alt+H", slot_a="Ctrl+F9", slot_b="Ctrl+F10", slot_c="Ctrl+F11"),
        show_osd=False,
        show_notification=True,
        move_active_streams=False,
        show_unavailable_ports=True,
        tray_click_action="settings",
        tray_sort_name="Jack - Headphone Switch",
        headphones_icon_style="studio_cans",
        headphones_color_style="monochrome",
        speakers_icon_style="studio_monitor",
        speakers_color_style="blue_accent",
        bluetooth_icon_style="bt_badge",
        bluetooth_color_style="emerald_accent",
        endpoint_icon_prefs={
            bt_id: TrayIconPref(style="bt_badge", color_style="emerald_accent", custom_path="")
        },
        auto_initialized=True,
    )
    save_config(cfg, cfg_path)
    loaded = load_config(cfg_path)
    assert loaded == cfg

    # Legacy v0.5.0 JSON without slot_c_id / toggle_mode / endpoint_icon_prefs still loads cleanly
    legacy_path = tmp_path / "legacy.json"
    legacy_path.write_text(
        '{"slot_a_id": "sink::a", "slot_b_id": "sink::b", "hotkeys": {"toggle_output": "Ctrl+Shift+X"}}',
        encoding="utf-8",
    )
    legacy = load_config(legacy_path)
    assert legacy.slot_c_id == ""
    assert legacy.toggle_mode == "slots_plus_bluetooth"
    assert legacy.bluetooth_icon_style == "earbuds"
    assert legacy.hotkeys.slot_c == ""


def test_set_custom_name_and_visibility_pruning() -> None:
    cfg = AppConfig()
    eid = "sink::card::port"
    cfg.set_custom_name(eid, "  Desk Speakers  ", "speakers")
    assert cfg.get_alias(eid).custom_name == "Desk Speakers"
    assert cfg.get_alias(eid).icon_type == "speakers"

    cfg.set_hidden(eid, True)
    assert cfg.get_alias(eid).hidden is True

    # Reset name while still hidden keeps entry
    cfg.set_custom_name(eid, "", "auto")
    assert eid in cfg.aliases
    assert cfg.get_alias(eid).hidden is True

    # Unhiding empty default entry prunes it cleanly
    cfg.set_hidden(eid, False)
    assert eid not in cfg.aliases

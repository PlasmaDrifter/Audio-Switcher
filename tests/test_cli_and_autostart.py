"""Tests for CLI commands and XDG autostart helpers."""

from __future__ import annotations

import json
from pathlib import Path

import headphone_switch
from headphone_switch_pkg.audio import AudioBackend
from headphone_switch_pkg.autostart import is_autostart_enabled, set_autostart_enabled


def test_autostart_create_and_remove_no_hardcoded_user_paths(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("shutil.which", lambda _name: None)
    desktop_file = tmp_path / "autostart" / "headphone-switch.desktop"
    entrypoint = tmp_path / "headphone_switch.py"
    entrypoint.write_text("#!/usr/bin/env python3\n", encoding="utf-8")

    assert is_autostart_enabled(desktop_file) is False
    assert set_autostart_enabled(True, autostart_file=desktop_file, entrypoint=entrypoint) is True
    assert is_autostart_enabled(desktop_file) is True

    text = desktop_file.read_text(encoding="utf-8")
    assert "X-GNOME-Autostart-enabled=true" in text
    assert str(entrypoint.resolve()) in text

    assert set_autostart_enabled(False, autostart_file=desktop_file) is True
    assert is_autostart_enabled(desktop_file) is False


def test_cli_list_status_toggle_and_switch(monkeypatch, tmp_path: Path, capsys, fake_runner) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setattr(headphone_switch, "AudioBackend", lambda: AudioBackend(runner=fake_runner))
    monkeypatch.setattr(headphone_switch, "send_ipc_command", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(headphone_switch, "show_kde_osd", lambda *_args, **_kwargs: False)

    assert headphone_switch.main(["--list", "--json"]) == 0
    list_out = json.loads(capsys.readouterr().out)
    names = {item["display_name"] for item in list_out["outputs"]}
    assert "Headphones" in names
    assert "Line Out" in names

    assert headphone_switch.main(["--status", "--json"]) == 0
    status_before = json.loads(capsys.readouterr().out)
    assert status_before["active_output"] == "Headphones"

    # Toggle switches to Line Out
    assert headphone_switch.main(["--toggle"]) == 0
    assert "Switched to: Line Out" in capsys.readouterr().out

    assert headphone_switch.main(["--status", "--json"]) == 0
    status_after = json.loads(capsys.readouterr().out)
    assert status_after["active_output"] == "Line Out"

    # Explicit switch back to Headphones
    assert headphone_switch.main(["--switch", "Headphones"]) == 0
    assert "Switched to: Headphones" in capsys.readouterr().out

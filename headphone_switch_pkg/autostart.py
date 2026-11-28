"""XDG autostart entry management without hardcoded user paths."""

from __future__ import annotations

import os
import shlex
import shutil
import sys
from pathlib import Path

from headphone_switch_pkg import APP_ID, APP_NAME


def get_autostart_dir() -> Path:
    """Return the XDG autostart directory."""
    xdg_config = os.environ.get("XDG_CONFIG_HOME", "").strip()
    base = Path(xdg_config).expanduser() if xdg_config else Path.home() / ".config"
    return base / "autostart"


def get_autostart_file() -> Path:
    """Return the path to Headphone Switch's autostart desktop entry."""
    return get_autostart_dir() / f"{APP_ID}.desktop"


def is_autostart_enabled(autostart_file: Path | None = None) -> bool:
    """Return True if the autostart desktop file exists and is not explicitly disabled."""
    target = autostart_file or get_autostart_file()
    if not target.is_file():
        return False
    try:
        for line in target.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("X-GNOME-Autostart-enabled="):
                return stripped.split("=", 1)[1].strip().lower() == "true"
            if stripped.startswith("Hidden="):
                return stripped.split("=", 1)[1].strip().lower() != "true"
    except OSError:
        return False
    return True


def _resolve_exec_command(entrypoint: Path | None = None) -> str:
    installed_bin = shutil.which(APP_ID)
    if installed_bin:
        return shlex.quote(installed_bin)
    script = entrypoint or (Path(__file__).resolve().parent.parent / "headphone_switch.py")
    return f"{shlex.quote(sys.executable)} {shlex.quote(str(script.resolve()))}"


def set_autostart_enabled(
    enabled: bool,
    autostart_file: Path | None = None,
    entrypoint: Path | None = None,
) -> bool:
    """Create or remove the XDG autostart desktop entry."""
    target = autostart_file or get_autostart_file()
    if not enabled:
        try:
            target.unlink(missing_ok=True)
            return True
        except OSError:
            return False

    exec_cmd = _resolve_exec_command(entrypoint)
    content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Version=1.0\n"
        f"Name={APP_NAME}\n"
        "GenericName=Audio Output Switcher\n"
        "Comment=System tray utility to switch between headphones and speakers\n"
        f"Exec={exec_cmd}\n"
        f"Icon={APP_ID}\n"
        "Terminal=false\n"
        "StartupNotify=false\n"
        "Categories=AudioVideo;Audio;Utility;\n"
        "X-GNOME-Autostart-enabled=true\n"
        f"StartupWMClass={APP_ID}\n"
        f"X-KDE-Wayland-AppId={APP_ID}\n"
    )
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        target.chmod(0o644)
        return True
    except OSError:
        return False

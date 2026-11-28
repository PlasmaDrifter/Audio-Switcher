# Audio Switcher (Headphone Switch)

A lightweight PyQt6 Linux system tray utility and CLI for PipeWire / PulseAudio (`pactl --format=json`) to toggle quickly between headphones, speakers, USB headsets, Bluetooth devices, HDMI outputs, and microphone input sources.

## Features

- **One-Click & Hotkey Toggling**: Left-click the system tray icon or press a global hotkey to switch between any two configured output endpoints (Slot A and Slot B).
- **Supports Port & Multi-Sink Audio**: Switches cleanly between ports on the same audio card (e.g., rear Line Out <-> front Headphones, or laptop speakers <-> headphone jack) as well as across separate sinks (USB DACs, Bluetooth headsets, HDMI/DisplayPort), migrating active playback streams automatically.
- **Rename Any Audio Output or Input Source**: Give custom friendly names, icons, and tray visibility settings to both output sinks/ports and microphone inputs (helpful if your motherboard or front/rear jacks have confusing or swapped system labels).
- **Customizable Tray Icons & Position**: Choose from 8 built-in Headphone icon styles, 8 built-in Speaker icon styles, 3 color schemes, or custom SVG/PNG icons, plus configurable alphabetical tray sort naming for KDE Plasma.
- **Native KDE Plasma Integration & Cross-Desktop Fallback**: Registers Wayland-safe global shortcuts via `org.kde.kglobalaccel` with conflict checking and displays Plasma OSD feedback (`org.kde.osdService`). On non-KDE desktops (GNOME, Hyprland, Sway, XFCE), bind `headphone-switch --toggle` in your desktop shortcut settings.
- **Live PipeWire / PulseAudio Sync**: Listens to `pactl subscribe` events so external device or port changes update the tray icon and tooltip immediately.

## Requirements

- Python 3.10+
- `PyQt6` (e.g., `python3-pyqt6` on Fedora/Debian/Ubuntu, `python-pyqt6` on Arch, or `pip install -r requirements.txt`)
- `pactl` supporting `--format=json` (`pipewire-pulse` or PulseAudio 16+)
- Optional (for KDE Plasma native global shortcuts & OSD): `dbus-python` (`python3-dbus`)

## Installation

```bash
git clone https://github.com/PlasmaDrifter/Audio-Switcher.git
cd Audio-Switcher
chmod +x install.sh uninstall.sh headphone_switch.py
./install.sh
```

`./install.sh` installs user-local files under `~/.local/` and `~/.config/autostart/` with no hardcoded paths:
- `~/.local/bin/headphone-switch`
- `~/.local/share/applications/headphone-switch.desktop`
- `~/.config/autostart/headphone-switch.desktop`
- `~/.local/share/icons/hicolor/scalable/apps/headphone-switch.svg`

To remove desktop integration:

```bash
./uninstall.sh
```

## Usage

Launch the tray icon:

```bash
headphone-switch
```

Open Settings (or Tray Icon picker):

```bash
headphone-switch --settings
headphone-switch --icons
```

CLI commands (communicates with the running tray instance over local IPC, or switches directly if the tray app is not running):

```bash
headphone-switch --toggle
headphone-switch --switch "Headphones"
headphone-switch --list
headphone-switch --status
headphone-switch --quit
```

If your headphones are plugged into the rear Line Out jack and speakers into the front jack, open **Settings -> Audio Sources & Outputs**, select each row to click **Rename / Icon...**, and assign Slot A and Slot B as desired.

## Development & Verification

```bash
ruff check .
mypy headphone_switch.py headphone_switch_pkg
pytest -v
```

## License

MIT License. See [LICENSE](LICENSE).

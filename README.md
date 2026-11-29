# Audio Switcher (Headphone Switch)

A lightweight PyQt6 Linux system tray utility and CLI for PipeWire / PulseAudio (`pactl --format=json`) to switch quickly between headphones, speakers, USB headsets, Bluetooth devices, HDMI outputs, and microphone input sources.

## Features

- **One-Click & Hotkey Toggling / Multi-Device Cycling**: Left-click the system tray icon or press a global hotkey (`Ctrl+Alt+H` by default on KDE when available) to cycle across configured slots (**Slot A / Slot B / Slot C**). Includes selectable **Toggle Shortcut Modes** (`Slots + Connected Bluetooth`, `Configured Quick-Toggle Slots Only`, or `Cycle All Visible Hardware Outputs`) so pairing Bluetooth earbuds or headsets automatically joins the toggle rotation and drops out cleanly when disconnected.
- **Supports Single-Card Ports & Multi-Sink Audio**: Switches cleanly between ports on the same audio card (e.g., rear Line Out <-> front Headphones, or laptop speakers <-> headphone jack) as well as across separate sinks (Bluetooth earbuds/headsets, USB DACs, HDMI/DisplayPort), automatically migrating active playback streams.
- **Rename Any Audio Output or Input Source**: Assign custom friendly names, icons, and tray menu visibility to both output sinks/ports and microphone inputs (ideal when motherboard or front/rear audio jacks have swapped or confusing system names).
- **Dynamic Customizable Tray Icons & Position**: Pick from 8 Headphone styles, 8 Speaker styles, and dynamic **Bluetooth**, **USB**, and **HDMI** icon cards (`Earbuds`, `Headset`, `Over-Ear`, `BT Badge`, `Speaker`, `Monitor`, `USB Audio`, `Theme`, or custom SVG/PNG files) with per-endpoint style persistence, 3 color schemes, live 22px tray preview strip, and configurable alphabetical tray sort naming for KDE Plasma.
- **Native KDE Plasma Integration & Cross-Desktop Fallback**: Registers Wayland-safe global shortcuts (`Toggle / Cycle Output` plus optional direct `Slot A`, `Slot B`, and `Slot C` hotkeys) via `org.kde.kglobalaccel` with system-wide and local conflict checking, and displays Plasma OSD feedback (`org.kde.osdService`). On non-KDE desktops (GNOME, Hyprland, Sway, XFCE), bind `headphone-switch --toggle` in your desktop shortcut settings.
- **Live PipeWire / PulseAudio Sync & Interactive Tray Menu**: Watches `pactl subscribe` events (with pre-open refresh checks) so connecting Bluetooth earbuds, plugging/unplugging jacks, or external audio changes immediately update the tray icon, tooltip, open Settings tabs, and the right-click menu—listing all available outputs for direct selection with the active output highlighted (`Active`, bold, radio-checked) and shortcut hints intact.

## Screenshots

### Audio Sources & Outputs
Assign **Slot A / B / C** quick-toggle endpoints, choose how the toggle shortcut handles newly connected Bluetooth or hardware devices, inspect live outputs and microphone inputs, and rename or hide any source.

![Audio Sources and Outputs Settings](screenshots/settings-sources.png)

### Hotkeys & Behavior
Configure native KDE global shortcuts (`Toggle / Cycle Output` and direct `Slot A`, `Slot B`, `Slot C` hotkeys) with live conflict checking, autostart on login, tray click behavior, OSD/notifications, and stream migration.

![Hotkeys and Behavior Settings](screenshots/settings-hotkeys.png)

### Tray Icons
Choose from Headphone styles, Speaker styles, and dynamically added Bluetooth / USB / HDMI device cards (such as `Earbuds`, `Headset`, `BT Badge`, custom SVG/PNG files), color schemes, and alphabetical tray sort naming with a live 22px preview strip.

![Tray Icons Settings](screenshots/settings-icons.png)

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

Open Settings (or jump straight to the Tray Icons picker):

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

#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ID="headphone-switch"
BIN_DIR="${HOME}/.local/bin"
APP_DIR="${XDG_DATA_HOME:-${HOME}/.local/share}/applications"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/autostart"
ICON_DIR="${XDG_DATA_HOME:-${HOME}/.local/share}/icons/hicolor/scalable/apps"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: python3 is required." >&2
    exit 1
fi

if ! python3 -c "import PyQt6" >/dev/null 2>&1; then
    echo "Warning: PyQt6 is not installed for $(command -v python3)." >&2
    echo "Install it via your package manager (e.g., python3-pyqt6) or 'pip install -r requirements.txt'." >&2
fi

if ! command -v pactl >/dev/null 2>&1; then
    echo "Warning: 'pactl' was not found in PATH. Install pipewire-pulse / pulseaudio-utils." >&2
fi

mkdir -p "${BIN_DIR}" "${APP_DIR}" "${AUTOSTART_DIR}" "${ICON_DIR}"

cat <<EOF > "${BIN_DIR}/${APP_ID}"
#!/bin/bash
exec python3 "${SCRIPT_DIR}/headphone_switch.py" "\$@"
EOF
chmod +x "${BIN_DIR}/${APP_ID}"
chmod +x "${SCRIPT_DIR}/headphone_switch.py"

if [ -f "${SCRIPT_DIR}/assets/${APP_ID}.svg" ]; then
    cp "${SCRIPT_DIR}/assets/${APP_ID}.svg" "${ICON_DIR}/${APP_ID}.svg"
fi

cat <<EOF > "${APP_DIR}/${APP_ID}.desktop"
[Desktop Entry]
Type=Application
Version=1.0
Name=Headphone Switch
GenericName=Audio Output Switcher
Comment=System tray utility to switch between headphones and speakers
Exec=${BIN_DIR}/${APP_ID} --settings
Icon=${APP_ID}
Terminal=false
StartupNotify=true
Categories=AudioVideo;Audio;Utility;
StartupWMClass=${APP_ID}
X-KDE-Wayland-AppId=${APP_ID}
EOF
chmod 644 "${APP_DIR}/${APP_ID}.desktop"

cat <<EOF > "${AUTOSTART_DIR}/${APP_ID}.desktop"
[Desktop Entry]
Type=Application
Version=1.0
Name=Headphone Switch
GenericName=Audio Output Switcher
Comment=System tray utility to switch between headphones and speakers
Exec=${BIN_DIR}/${APP_ID}
Icon=${APP_ID}
Terminal=false
StartupNotify=false
Categories=AudioVideo;Audio;Utility;
X-GNOME-Autostart-enabled=true
StartupWMClass=${APP_ID}
X-KDE-Wayland-AppId=${APP_ID}
EOF
chmod 644 "${AUTOSTART_DIR}/${APP_ID}.desktop"

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$(dirname "$(dirname "${ICON_DIR}")")" >/dev/null 2>&1 || true
fi

echo "Headphone Switch installed:"
echo "  Binary:    ${BIN_DIR}/${APP_ID}"
echo "  Menu:      ${APP_DIR}/${APP_ID}.desktop"
echo "  Autostart: ${AUTOSTART_DIR}/${APP_ID}.desktop"
echo "  Icon:      ${ICON_DIR}/${APP_ID}.svg"

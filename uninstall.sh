#!/bin/bash
set -euo pipefail

APP_ID="headphone-switch"
BIN_FILE="${HOME}/.local/bin/${APP_ID}"
APP_FILE="${XDG_DATA_HOME:-${HOME}/.local/share}/applications/${APP_ID}.desktop"
AUTOSTART_FILE="${XDG_CONFIG_HOME:-${HOME}/.config}/autostart/${APP_ID}.desktop"
ICON_FILE="${XDG_DATA_HOME:-${HOME}/.local/share}/icons/hicolor/scalable/apps/${APP_ID}.svg"

if [ -x "${BIN_FILE}" ]; then
    "${BIN_FILE}" --quit >/dev/null 2>&1 || true
fi

rm -f "${BIN_FILE}" "${APP_FILE}" "${AUTOSTART_FILE}" "${ICON_FILE}"

echo "Headphone Switch desktop integration removed."
echo "Note: User configuration remains at ${XDG_CONFIG_HOME:-${HOME}/.config}/${APP_ID}/config.json"

#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APPS="${HOME}/.local/share/applications"
ICONS="${HOME}/.local/share/icons/hicolor/scalable/apps"

chmod +x "${DIR}/run.sh" "${DIR}/webapp/run.sh" "${DIR}/isynapse_cli.py"
mkdir -p "$APPS" "$ICONS"
install -m 0644 "${DIR}/assets/icon.svg" "$ICONS/input-synapse.svg"

cat > "$APPS/input-synapse.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Input Synapse
Comment=Razer Orbweaver preset editor for input-remapper (local web UI)
Exec="${DIR}/run.sh"
Icon=input-synapse
Terminal=true
Categories=Utility;Settings;HardwareSettings;
Keywords=input-remapper;orbweaver;razer;keyboard;preset;
StartupNotify=true
EOF

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APPS" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "${HOME}/.local/share/icons/hicolor" >/dev/null 2>&1 || true
fi

echo "Installed Input Synapse launcher."
echo "Look for 'Input Synapse' in your application menu, or run:"
echo "  ${DIR}/run.sh"
echo "The terminal will print the local and network URLs."

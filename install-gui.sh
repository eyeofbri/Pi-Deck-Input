#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 ]] || { echo 'Run sudo bash install-gui.sh'; exit 1; }
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
[[ -f /opt/pi-deck-input/main.py ]] || { echo 'Run sudo bash install.sh first'; exit 1; }
apt-get install -y python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 pkexec
install -d -m 755 /opt/pi-deck-input/gui /opt/pi-deck-input/assets /usr/local/libexec /usr/local/share/applications /usr/local/share/icons/hicolor/256x256/apps
install -m 644 gui/*.py gui/*.desktop /opt/pi-deck-input/gui/
install -m 644 assets/pi-deck-input.png /opt/pi-deck-input/assets/
install -m 644 uninstall.sh /opt/pi-deck-input/uninstall.sh
install -m 755 gui/pi-deck-input-admin /usr/local/libexec/pi-deck-input-admin
install -m 644 gui/pi-deck-input.desktop /usr/local/share/applications/
install -m 644 assets/pi-deck-input.png assets/pi-deck-input-[1-4].png /usr/local/share/icons/hicolor/256x256/apps/
if command -v gtk-update-icon-cache >/dev/null; then gtk-update-icon-cache -f -t /usr/local/share/icons/hicolor || true; fi
echo 'Open Accessories > Pi-Deck-Input. Enable the tray in System if desired.'
install -m 755 gui/pi-deck-input-control /usr/local/libexec/pi-deck-input-control
install -m 644 gui/49-pi-deck-input.rules /etc/polkit-1/rules.d/49-pi-deck-input.rules
# Explicit opt-in: sudo usermod -aG pi-deck-admin USER, then log out and in.
echo 'To authorize daily controls: sudo usermod -aG pi-deck-admin YOUR_USERNAME; log out and back in.'

#!/usr/bin/env bash
set -euo pipefail
mount_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
/usr/bin/python3 -c 'import dbus,gi; from gi.repository import GLib'
command -v rfcomm >/dev/null
command -v sdptool >/dev/null
sudo install -d -m 755 /usr/local/lib/astroberry-mount
sudo install -m 644 "$mount_root/integration/mount_bluetooth.py" /usr/local/lib/astroberry-mount/mount_bluetooth.py
sudo install -m 644 "$mount_root/integration/mount_bluetooth_service.py" /usr/local/lib/astroberry-mount/mount_bluetooth_service.py
sudo install -m 644 "$mount_root/deploy/astro-mount-link.service" /etc/systemd/system/astro-mount-link.service
# Remove only the obsolete rule created by the initial helper installation.
if sudo test -f /etc/sudoers.d/astroberry-mount-link && sudo grep -q '/usr/local/lib/astroberry-mount/mount_bluetooth.py' /etc/sudoers.d/astroberry-mount-link; then
  sudo rm /etc/sudoers.d/astroberry-mount-link
fi
sudo systemctl daemon-reload
sudo systemd-analyze verify astro-mount-link.service
sudo systemctl enable --now astro-mount-link.service
echo 'Installed restricted local Bluetooth broker. No package, pairing, Bluetooth restart or motion performed.'

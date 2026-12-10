#!/usr/bin/env bash
# Install ONLY the optional power component; do not run the legacy full installer.
set -euo pipefail
power_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
[[ $(uname -s) == Linux ]] || { echo 'Linux required' >&2; exit 1; }
id astroberry >/dev/null
getent group i2c >/dev/null
if ! /usr/bin/python3 -c 'import smbus2' 2>/dev/null; then
  sudo apt-get install -y python3-smbus2
fi
if ! id astro-power >/dev/null 2>&1; then
  sudo useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin --gid astroberry --groups i2c astro-power
fi
sudo install -d -m 755 /usr/local/lib/astroberry-power/power
for power_file in "$power_root"/integration/power/*.py; do
  sudo install -m 644 "$power_file" /usr/local/lib/astroberry-power/power/
done
sudo install -m 644 "$power_root/integration/astro_power.py" "$power_root/integration/gps_status.py" /usr/local/lib/astroberry-power/
sudo install -d -m 750 -o root -g astroberry /etc/astro-power
if [[ ! -e /etc/astro-power/config.json ]]; then
  sudo install -m 640 -o root -g astroberry "$power_root/deploy/astro-power/config.json" /etc/astro-power/config.json
  sudo /usr/bin/python3 -c 'import json,pwd; p="/etc/astro-power/config.json"; c=json.load(open(p)); c["application_uid"]=pwd.getpwnam("astroberry").pw_uid; open(p,"w").write(json.dumps(c,indent=2)+"\n")'
fi
power_bus="$(sudo /usr/bin/python3 -c 'import sys; sys.path.insert(0,"/usr/local/lib/astroberry-power"); from power.config import load_config; print(load_config()["bus"])')"
sed "s|DeviceAllow=/dev/i2c-1 rw|DeviceAllow=/dev/i2c-${power_bus} rw|" "$power_root/deploy/astro-power/astro-power.service" | sudo tee /etc/systemd/system/astro-power.service >/dev/null
power_uid="$(id -u astroberry)"
sed "s/user@1000.service/user@${power_uid}.service/" "$power_root/deploy/astro-power/astro-power-shutdown.service" | sudo tee /etc/systemd/system/astro-power-shutdown.service >/dev/null
sudo install -D -m 755 "$power_root/deploy/astro-power/astro-power-cut" /usr/lib/systemd/system-shutdown/astro-power-cut
sudo install -D -m 644 "$power_root/deploy/astro-power/50-astro-power.rules" /etc/polkit-1/rules.d/50-astro-power.rules
sudo systemctl daemon-reload
sudo systemd-analyze verify astro-power.service astro-power-shutdown.service
sudo systemctl enable astro-power.service astro-power-shutdown.service
# Idempotent install does not restart an already running power coordinator.
sudo systemctl start astro-power.service astro-power-shutdown.service
for power_wait in {1..30}; do
  [[ -S /run/astro-power/control.sock ]] && break
  sleep 0.1
done
echo 'Power component installed. Existing config preserved; default simulation, real shutdown disabled.'
echo 'I2C boot/pins are NOT enabled by this installer. See docs/POWER-CONTROL.md before physical validation.'

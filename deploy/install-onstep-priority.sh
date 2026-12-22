#!/usr/bin/env bash
# Own driver only. Never overwrite /usr/bin/indi_lx200generic or restart INDI.
set -euo pipefail
priority_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
priority_binary="$priority_root/run/onstep-priority-build/bin/indi_lx200_OnStep"
python3 - "$priority_root" <<'PY'
import pathlib,json,hashlib,sys
p=pathlib.Path(sys.argv[1]);b=p/'run/onstep-priority-build'
m=json.loads((b/'build-manifest.json').read_text());assert m['runtimeVersion']=='2.2.1'
assert hashlib.sha256((b/'bin/indi_lx200_OnStep').read_bytes()).hexdigest()==m['binarySha256']
v=json.loads((b/'validated.json').read_text())
assert v['binarySha256']==m['binarySha256'] and v['cooperative'] and v['fakePtyOnly'] and v['reversalAndStop']
assert v.get('rotatorAckAndNegativeAngle'), 'compiled rotator validation required'
assert v.get('focusSteps'), 'compiled AXIS4 validation required'
assert 0<=v['rateAckMs']<250
print('Build manifest and compiled-driver PTY validation verified.')
PY
sudo install -d -m 755 /usr/local/libexec/astroberry
if ! sudo cmp -s "$priority_binary" /usr/local/libexec/astroberry/indi_lx200_OnStep; then
    sudo install -m 755 "$priority_binary" /usr/local/libexec/astroberry/indi_lx200_OnStep
fi
sudo chown root:root /usr/local/libexec/astroberry/indi_lx200_OnStep
sudo chmod 755 /usr/local/libexec/astroberry/indi_lx200_OnStep
sed "s|@PROJECT_ROOT@|$priority_root|g" "$priority_root/deploy/astro-onstep-priority.service" | sudo tee /etc/systemd/system/astro-onstep-priority.service >/dev/null
sudo systemctl daemon-reload
sudo systemd-analyze verify astro-onstep-priority.service
sudo systemctl enable --now astro-onstep-priority.service
echo 'Own driver selector enabled. Only a disconnected, idle legacy OnStep can be replaced; no hardware connection is started.'

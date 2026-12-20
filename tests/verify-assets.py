from pathlib import Path
from html.parser import HTMLParser
import json, re
p=Path(__file__).parent.parent/'frontend'
class Parser(HTMLParser):
    def __init__(self):
        super().__init__(); self.ids=[]; self.refs=[]; self.uses=[]; self.scripts=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.append(a['id'])
        for key in ['src','href']:
            if key in a:
                if a[key].startswith('#'):self.uses.append(a[key][1:])
                else:self.refs.append(a[key])
        if tag=='script':self.scripts.append(a.get('src','').split('?',1)[0])
h=Parser();h.feed((p/'index.html').read_text(encoding='utf-8'))
assert len(h.ids)==len(set(h.ids))
assert set(h.uses)<=set(h.ids)
assert h.scripts==['framing.js','profiles.js','data/atlas-catalog.js','data/planetarium-sky.js','vendor/d3.v3.min.js','planetarium.js','vendor/stellarium/stellarium-web-engine.js','sky-sensors.js','sky-time.js','stellarium-renderer.js','atlas.js','mosaic.js','app.js','profiles-ui.js','capture-ui.js','camera-ui.js','atlas-ui.js','planetarium-ui.js','stellarium-ui.js','sky-sensors-ui.js','sky-time-ui.js','mosaic-ui.js','planning-ui.js','desktop-ui.js','gps-ui.js','battery.js','battery-ui.js','ekos-ui.js','kstars-ui.js','files-ui.js','live-ui.js','image-preview-ui.js','polar-ui.js','polar-correction-ui.js','alignment-ui.js','mount-ui.js','mount-link-ui.js','ekos-session-ui.js','native-profiles-ui.js','home-ui.js','real-only-ui.js','rotator-ui.js','sky-menu-ui.js','focus-ui.js','landscape.js']
for ref in h.refs:
    assert not ref.startswith(('http:','https:','//'))
    assert (p/ref.split('?',1)[0]).is_file(),ref
for name in ['app.js','framing.js','profiles.js','profiles-ui.js','capture-sequence.js','capture-ui.js','atlas.js','atlas-ui.js','planetarium-ui.js','battery.js','mosaic.js','mosaic-ui.js','planning-ui.js','desktop-ui.js','stellarium-renderer.js','stellarium-ui.js','sky-sensors.js','sky-sensors-ui.js','sky-time.js','sky-time-ui.js']:
    text=(p/name).read_text(encoding='utf-8')
    assert not re.search(r'fetch\s*\(|new\s+WebSocket|serviceWorker\.register',text),name
    assert '\ufffd' not in text
for name in ['mount-profile-name','fov-caption','frame-ratio','sensor-note','fullscreen-button','sequence-badge','exposure-clock','camera-config-button','session-target','target-coordinate-info','atlas-button']:
    assert name in h.ids
m=json.loads((p/'manifest.json').read_text(encoding='utf-8'))
assert m['scope']=='/pwa/' and m['orientation']=='landscape'
print('PASS: assets, SVG, IDs, ordem dos scripts, manifesto, UTF-8 e isolamento sem comandos de equipamentos')

# Only the isolated camera adapter can POST to a fixed local bridge allowlist.
camera=(p/'camera-ui.js').read_text(encoding='utf-8')
assert camera.count('fetch(')==1 and "bridge/camera" in camera and "'X-Astroberry-CSRF'" in camera
assert "url.origin!==location.origin" in camera
assert not re.search(r'new\s+WebSocket|serviceWorker\.register',camera)

# Ekos has one fixed same-origin GET for the collector snapshot; no RPC/write API.
ekos=(p/'ekos-ui.js').read_text(encoding='utf-8')
assert ekos.count('fetch(')==1 and "method:'GET'" in ekos
assert "telemetry/ekos.json" in ekos and "url.origin!==location.origin" in ekos
assert not re.search(r'new\s+WebSocket|serviceWorker\.register',ekos)

kstars=(p/'kstars-ui.js').read_text(encoding='utf-8')
assert kstars.count('fetch(')==1 and "method:'GET'" in kstars and "bridge/catalog" in kstars
assert "url.origin!==location.origin" in kstars
assert not re.search(r'new\s+WebSocket|serviceWorker\.register',kstars)

for name in ['files-ui.js','live-ui.js','image-preview-ui.js','polar-ui.js','alignment-ui.js','mount-ui.js','mount-link-ui.js','ekos-session-ui.js','native-profiles-ui.js']:
 text=(p/name).read_text(encoding='utf-8')
 assert "url.origin!==location.origin" in text
 assert not re.search(r'new\s+WebSocket|serviceWorker\.register',text)

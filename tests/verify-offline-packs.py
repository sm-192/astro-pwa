from pathlib import Path
import json,hashlib,re
p=Path(__file__).parent.parent/'frontend/vendor/stellarium/skydata'
m=json.loads((p/'offline-packs.json').read_text(encoding='utf-8'))
assert m['offline'] and m['starsMaxMagnitude']==12
assert len(m['files'])==1020+768+1
assert sum(f['bytes'] for f in m['files'])==m['totalBytes']<160*1024*1024
for item in m['files']:
 f=(p/item['path']).resolve();assert f.is_relative_to(p.resolve())
 data=f.read_bytes();assert len(data)==item['bytes']
 assert hashlib.sha256(data).hexdigest()==item['sha256'],str(f)
 assert data[:4] in [b'EPHE',b'RIFF']
for folder in ['stars-deep','surveys/dss']:
 text=(p/folder/'properties').read_text(encoding='utf-8')
 assert re.search(r'^hips_order\s*=\s*3\s*$',text,re.M)
 assert (p/folder/'properties.upstream.txt').is_file()
print('PASS: 1789 assets locais, formatos, cobertura dos niveis, hashes e limite de disco:',round(m['totalBytes']/1048576,2),'MiB')

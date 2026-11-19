from pathlib import Path
import importlib.util,json,hashlib,struct,zlib,sys
root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('gaia',root/'tools/build-gaia16.py');gaia=importlib.util.module_from_spec(spec);spec.loader.exec_module(gaia)
# Synthetic EPH tests: boundary, row shuffle, identical coordinates/IDs, child flags.
def sample(mags):
 row=12;columns=struct.pack('<4sc3xIII',b'gmag',b'f',196608,0,4)+struct.pack('<4sc3xIII',b'gaia',b'Q',0,4,8)
 raw=b''.join(struct.pack('<fQ',m,1000+i) for i,m in enumerate(mags));shuffled=b''.join(raw[j::row] for j in range(row));compressed=zlib.compress(shuffled)
 payload=struct.pack('<IQ4I',3,256,1,row,2,len(mags))+columns+struct.pack('<II',len(raw),len(compressed))+compressed
 return b'EPHE\x02\0\0\0'+b'GAIA'+struct.pack('<I',len(payload))+payload+b'\0'*4
for mags,expected,children in [([15,16,16.1],[15,16],0),([13,12],[13,12],15),([17,18],[],0),([16],[16],15)]:
 out,mask,count,lo,hi=gaia.filtered(sample(mags));_,_,row,n,_,raw,values=gaia.decode(out)
 assert values==expected and count==n==len(expected) and mask==children
 assert [struct.unpack_from('<Q',raw,i*row+4)[0] for i in range(n)]==[1000+i for i,x in enumerate(mags) if x<=16]
p=root/'frontend/vendor/stellarium/skydata/gaia16'
if not (p/'manifest.json').is_file() or not (p/'READY.json').is_file():
 assert '--required' not in sys.argv,'Pacote completo Gaia obrigatorio neste destino'
 print('PASS: filtro EPH G<=16 e IDs; SKIP: pacote opcional completo nao instalado neste checkout')
 sys.exit(0)
m=json.loads((p/'manifest.json').read_text(encoding='utf-8'))
assert m['complete'] and m['band']=='Gaia G' and m['magnitudeLimit']==16
ready=json.loads((p/'READY.json').read_text(encoding='utf-8'));assert ready['manifestSha256']==hashlib.sha256((p/'manifest.json').read_bytes()).hexdigest()
entries={f['path']:f for f in m['files']};stars=0;total=0
for name,f in entries.items():
 file=(p/name).resolve();assert file.is_relative_to(p.resolve());data=file.read_bytes();assert len(data)==f['bytes'] and hashlib.sha256(data).hexdigest()==f['sha256']
 _,_,_,count,_,_,mags=gaia.decode(data);assert count==f['stars'] and all(g<=16 for g in mags)
 stars+=count;total+=len(data)
 order=int(name.split('/')[0][6:]);pix=int(Path(name).stem[4:])
 if order>3:assert f'Norder{order-1}/Dir{pix//4//10000*10000}/Npix{pix//4}.eph' in entries
 if f['children']:
  for i in range(4):assert f'Norder{order+1}/Dir{(pix*4+i)//10000*10000}/Npix{pix*4+i}.eph' in entries
for pix in range(768):assert f'Norder3/Dir0/Npix{pix}.eph' in entries
assert stars==m['starCount'] and total==m['totalBytes']
print('PASS: filtro G<=16, IDs preservados, shuffle, borda 16, cobertura hierarquica, hashes;',stars,'estrelas,',round(total/1048576,2),'MiB')

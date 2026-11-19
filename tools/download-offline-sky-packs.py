"""Download limitado, fora da aplicacao; TLS validado e fontes preservadas."""
from pathlib import Path
import urllib.request,concurrent.futures,json,hashlib,threading,re
p=Path(__file__).resolve().parents[1]/'frontend/vendor/stellarium/skydata'
base='https://stellarium.sfo2.cdn.digitaloceanspaces.com/surveys/'
limit=160*1024*1024;total=0;lock=threading.Lock();entries=[]
def get(url):
 for attempt in range(3):
  try:
   with urllib.request.urlopen(url,timeout=30) as r:
    data=r.read(4*1024*1024+1)
    if len(data)>4*1024*1024:raise ValueError('Asset grande demais')
    return data
  except Exception:
   if attempt==2:raise
def save(job):
 global total
 url,dst,kind=job
 data=dst.read_bytes() if dst.exists() else get(url)
 assert data[:4]==(b'EPHE' if kind=='eph' else b'RIFF'),str(dst)
 with lock:
  total+=len(data)
  if total>limit:raise ValueError('Orcamento de download excedido')
 dst.parent.mkdir(parents=True,exist_ok=True)
 if not dst.exists():dst.write_bytes(data)
 return {'path':dst.relative_to(p).as_posix(),'url':url,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
for source,folder,maxorder,kind in [('stars/v1','stars-deep',3,'eph'),('dss/v1','surveys/dss',3,'webp')]:
 dst=p/folder;dst.mkdir(parents=True,exist_ok=True)
 properties=get(base+source+'/properties');(dst/'properties.upstream.txt').write_bytes(properties)
 text=properties.decode();text=re.sub(r'^hips_order\s*=.*$',f'hips_order = {maxorder}',text,flags=re.M)
 if not re.search(r'^hips_order\s*=',text,re.M):text+=f'\nhips_order = {maxorder}\n'
 minorder=3 if kind=='webp' else 0
 text+=f'\nhips_order_min = {minorder}\n'
 (dst/'properties').write_text(text,encoding='utf-8')
 jobs=[]
 for order in range(minorder,maxorder+1):
  for pix in range(12*4**order):
   rel=f'Norder{order}/Dir{pix//10000*10000}/Npix{pix}.{kind}'
   jobs.append((base+source+'/'+rel,dst/rel,kind))
 with concurrent.futures.ThreadPoolExecutor(8) as pool:
  for i,entry in enumerate(pool.map(save,jobs),1):
   entries.append(entry)
   if i%100==0:print(folder,i,'/',len(jobs),round(total/1048576,1),'MiB',flush=True)
 # HiPS v1.31 requests overview at order_min, not the public survey's usual order3.
 if kind=='webp':
  url=base+source+'/Norder3/Allsky.webp'
  try:entries.append(save((url,dst/'Norder3/Allsky.webp',kind)))
  except Exception as e:print('Overview opcional ausente; mosaicos completos locais:',type(e).__name__,flush=True)
manifest={'source':base,'starsMaxMagnitude':12,'starsMaxOrder':3,'dssMaxOrder':3,'offline':True,'totalBytes':total,'files':entries,'credits':'Stellarium star survey; DSS STScI/NASA, colored and HEALPix by CDS, CNRS/Unistra. Original properties and acknowledgements preserved.'}
(p/'offline-packs.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print('PACOTES VERIFICADOS',len(entries),'arquivos',round(total/1048576,2),'MiB',flush=True)

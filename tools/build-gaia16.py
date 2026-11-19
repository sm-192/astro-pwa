"""Pacote Gaia G<=16 offline. Execucao manual no desenvolvimento, nunca pela PWA.

Leitura do EPH v3 conforme src/eph-file.c do Stellarium Web Engine.
Cache original preservado; publicacao somente apos cobertura integral verificada.
"""
from pathlib import Path
import argparse,concurrent.futures,hashlib,json,math,struct,urllib.request,zlib,datetime,shutil,http.client,threading

BASE='https://stellarium.sfo2.cdn.digitaloceanspaces.com/surveys/gaia/v1/'
LIMIT=16.0
def decode(blob):
 assert blob[:8]==b'EPHE\x02\x00\x00\x00'
 offset=8;payload=None
 while offset<len(blob):
  tag,size=struct.unpack_from('<4sI',blob,offset)
  if tag==b'GAIA':payload=blob[offset+8:offset+8+size]
  offset+=size+12
 assert payload is not None
 version,nuniq,flags,row,ncol,nrows=struct.unpack_from('<IQ4I',payload)
 assert version==3 and row<=4096 and nrows<=1000000
 columns=[struct.unpack_from('<4sc3xIII',payload,28+i*20) for i in range(ncol)]
 gcol=next(c for c in columns if c[0]==b'gmag');assert gcol[1]==b'f' and gcol[2]==196608
 ofs=28+ncol*20;ulen,clen=struct.unpack_from('<II',payload,ofs)
 assert ulen==row*nrows and ulen<64*1024*1024
 raw=zlib.decompress(payload[ofs+8:ofs+8+clen]);assert len(raw)==ulen
 if flags&1:
  interleaved=bytearray(ulen)
  for j in range(row):interleaved[j::row]=raw[j*nrows:(j+1)*nrows]
  raw=bytes(interleaved)
 mags=[struct.unpack_from('<f',raw,i*row+gcol[3])[0] for i in range(nrows)]
 assert all(math.isfinite(x) for x in mags)
 return payload,ofs,row,nrows,flags,raw,mags

def filtered(blob):
 payload,ofs,row,nrows,flags,raw,mags=decode(blob)
 keep=[i for i,m in enumerate(mags) if m<=LIMIT]
 rows=b''.join(raw[i*row:(i+1)*row] for i in keep)
 if flags&1:rows=b''.join(rows[j::row] for j in range(row))
 header=bytearray(payload[:ofs]);struct.pack_into('<I',header,24,len(keep))
 compressed=zlib.compress(rows,6)
 body=bytes(header)+struct.pack('<II',len(rows),len(compressed))+compressed
 # Child mask is set explicitly. Original survey packs globally brighter sources
 # into parents; a max brighter than the cutoff means every child is fainter.
 children=15 if mags and max(mags)<=LIMIT else 0
 meta=json.dumps({'children_mask':children},separators=(',',':')).encode()
 def chunk(tag,data):return tag+struct.pack('<I',len(data))+data+struct.pack('<I',zlib.crc32(tag+data))
 out=b'EPHE\x02\x00\x00\x00'+chunk(b'JSON',meta)+chunk(b'GAIA',body)
 _,_,_,count,_,_,check=decode(out);assert count==len(keep) and all(x<=LIMIT for x in check)
 return out,children,len(keep),min(check) if check else None,max(check) if check else None

def run():
 parser=argparse.ArgumentParser();parser.add_argument('--cache',type=Path,required=True);parser.add_argument('--max-download-mib',type=int,default=2048);parser.add_argument('--workers',type=int,default=12)
 args=parser.parse_args();root=Path(__file__).resolve().parents[1];dst=root/'frontend/vendor/stellarium/skydata/gaia16';dst.mkdir(parents=True,exist_ok=True)
 args.cache.mkdir(parents=True,exist_ok=True)
 required=args.max_download_mib*1048576*2+2*1024**3
 assert min(shutil.disk_usage(dst).free,shutil.disk_usage(args.cache).free)>required,'Espaco insuficiente para cache, pacote e margem; nenhum dado deve ser apagado automaticamente'
 connections=threading.local()
 def fetch(rel):
  cached=args.cache/rel
  if cached.exists():
   blob=cached.read_bytes();valid=True
   if rel.endswith('.eph'):
    i=8;valid=blob[:4]==b'EPHE'
    while valid and i+8<=len(blob):i+=struct.unpack_from('<I',blob,i+4)[0]+12
    valid=valid and i==len(blob)
   if valid:return blob
   backup=cached.with_name(cached.name+'.partial-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
   shutil.copy2(cached,backup);assert backup.read_bytes()==blob
  for attempt in range(3):
   try:
    if not getattr(connections,'conn',None):connections.conn=http.client.HTTPSConnection('stellarium.sfo2.cdn.digitaloceanspaces.com',timeout=30)
    connections.conn.request('GET','/surveys/gaia/v1/'+rel,headers={'Connection':'keep-alive'})
    response=connections.conn.getresponse();blob=response.read(4*1024*1024+1)
    if response.status!=200:raise RuntimeError('HTTP '+str(response.status)+' para '+rel)
    assert len(blob)<=4*1024*1024
    cached.parent.mkdir(parents=True,exist_ok=True);cached.write_bytes(blob);return blob
   except Exception as error:
    print('RETRY',rel,attempt+1,type(error).__name__,str(error),flush=True)
    if getattr(connections,'conn',None):connections.conn.close();connections.conn=None
    if attempt==2:raise
 props=fetch('properties');(dst/'properties.upstream.txt').write_bytes(props)
 entries=[];total=0;source_bytes=0;stars=0;level=[(3,i) for i in range(768)];maxorder=3
 def process(node):
  order,pix=node;rel=f'Norder{order}/Dir{pix//10000*10000}/Npix{pix}.eph';blob=fetch(rel)
  file=dst/rel;file.parent.mkdir(parents=True,exist_ok=True)
  valid=False
  if file.exists():
   out=file.read_bytes()
   try:
    _,_,_,count,_,_,mags=decode(out);assert all(x<=LIMIT for x in mags)
    assert out[8:12]==b'JSON';meta_size=struct.unpack_from('<I',out,12)[0];children=json.loads(out[16:16+meta_size])['children_mask'];lo=min(mags) if mags else None;hi=max(mags) if mags else None;valid=True
   except Exception:
    backup=file.with_name(file.name+'.partial-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));shutil.copy2(file,backup);assert backup.read_bytes()==out
  if not valid:
   out,children,count,lo,hi=filtered(blob);file.write_bytes(out)
  return {'path':rel,'sha256':hashlib.sha256(out).hexdigest(),'sourceSha256':hashlib.sha256(blob).hexdigest(),'bytes':len(out),'sourceBytes':len(blob),'stars':count,'minG':lo,'maxG':hi,'children':children},node
 with concurrent.futures.ThreadPoolExecutor(args.workers) as pool:
  while level:
   nextlevel=[]
   for i,(entry,(order,pix)) in enumerate(pool.map(process,level),1):
    entries.append(entry);total+=entry['bytes'];source_bytes+=entry['sourceBytes'];stars+=entry['stars'];maxorder=max(maxorder,order)
    if source_bytes>args.max_download_mib*1048576:raise RuntimeError('Limite de download atingido; cache preservado, pacote nao habilitado')
    if entry['children']:
     assert order<10,'Rever profundidade maxima antes de continuar'
     nextlevel.extend((order+1,pix*4+j) for j in range(4))
    if i%200==0:print('nivel',order,i,'/',len(level),'saida',round(total/1048576,1),'MiB','origem',round(source_bytes/1048576,1),'MiB','estrelas',stars,flush=True)
   print('NIVEL CONCLUIDO',maxorder,'proximo',len(nextlevel),flush=True);level=nextlevel
 text=props.decode()+f'\nhips_order = {maxorder}\nmax_vmag = 16\nmin_vmag = 12\n'
 (dst/'properties').write_text(text,encoding='utf-8',newline='\n')
 manifest={'format':'astroberry-gaia16-offline','version':1,'complete':True,'band':'Gaia G','magnitudeLimit':LIMIT,'source':BASE,'minOrder':3,'maxOrder':maxorder,'starCount':stars,'totalBytes':total,'sourceBytes':source_bytes,'files':sorted(entries,key=lambda f:f['path']),'note':'Subset G<=16; native renderer uses provided estimated V when present, otherwise G. No guiding or hardware integration.'}
 (dst/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8',newline='\n')
 ready={'complete':True,'band':'Gaia G','magnitudeLimit':LIMIT,'starCount':stars,'totalBytes':total,'manifestSha256':hashlib.sha256((dst/'manifest.json').read_bytes()).hexdigest()}
 (dst/'READY.json').write_text(json.dumps(ready,indent=2),encoding='utf-8',newline='\n')
 print('PACOTE COMPLETO',len(entries),'tiles',stars,'estrelas',round(total/1048576,2),'MiB',flush=True)
if __name__=='__main__':run()

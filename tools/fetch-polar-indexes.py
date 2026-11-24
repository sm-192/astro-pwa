"""Fetch small/wide-field astrometry indexes on the Pi. No camera/driver calls."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,shutil,urllib.request

BASE='https://data.astrometry.net/4200/'
ROOT=Path(__file__).resolve().parents[1]/'run/astrometry'

def main():
    ROOT.mkdir(parents=True,exist_ok=True)
    folder=ROOT/'indexes';folder.mkdir(exist_ok=True)
    if shutil.disk_usage(ROOT).free<400*1024*1024:raise RuntimeError('Need 400 MiB free on Pi')
    sums=urllib.request.urlopen(BASE+'md5sums.txt',timeout=30).read().decode()
    expected={line.split()[-1].lstrip('*'):line.split()[0] for line in sums.splitlines() if len(line.split())==2}
    names=[f'index-{n}.fits' for n in range(4208,4220)]
    def fetch(name):
        final=folder/name
        if not final.exists():
            part=folder/(name+'.part')
            with urllib.request.urlopen(BASE+name,timeout=30) as source,part.open('wb') as target:
                shutil.copyfileobj(source,target,1024*1024)
            if hashlib.md5(part.read_bytes()).hexdigest()!=expected[name]:raise RuntimeError('Index checksum mismatch: '+name)
            part.rename(final)
        data=final.read_bytes()
        if hashlib.md5(data).hexdigest()!=expected[name] or not data.startswith(b'SIMPLE'):raise RuntimeError('Existing index invalid: '+name)
        print('VERIFIED',name,len(data),flush=True)
        return dict(name=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),md5=expected[name])
    with ThreadPoolExecutor(max_workers=3) as pool:files=list(pool.map(fetch,names))
    extra=folder/'index-4119.fits';url='https://raw.githubusercontent.com/dstndstn/astrometry.net/main/demo/index-4119.fits'
    expected_sha='79b36eea45b72448c8471f6e8af0e1c8635a3821d04f1a23d6cf5ecd5f59d31c'
    if not extra.exists():
        data=urllib.request.urlopen(url,timeout=30).read()
        if hashlib.sha256(data).hexdigest()!=expected_sha:raise RuntimeError('Wide-field index checksum mismatch')
        extra.write_bytes(data)
    data=extra.read_bytes()
    if hashlib.sha256(data).hexdigest()!=expected_sha:raise RuntimeError('Existing wide-field index invalid')
    files.append(dict(name=extra.name,source=url,bytes=len(data),sha256=expected_sha))
    (ROOT/'demo-CREDITS.txt').write_bytes(urllib.request.urlopen('https://raw.githubusercontent.com/dstndstn/astrometry.net/main/demo/CREDITS',timeout=30).read())
    (ROOT/'indexes.json').write_text(json.dumps(dict(source=BASE,files=files,coverage='4208-4219 and Tycho 4119: initial wide fields; narrower fields need smaller-scale indexes'),indent=2))
    (ROOT/'astrometry.cfg').write_text('add_path '+str(folder)+'\nautoindex\ninparallel\ncpulimit 60\n')
    print('READY',round(sum(f['bytes'] for f in files)/1048576,2),'MiB',flush=True)

if __name__=='__main__':main()

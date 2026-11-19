from pathlib import Path
from html.parser import HTMLParser
import urllib.request,urllib.error,urllib.parse,hashlib,json,re,sys
root=Path(__file__).resolve().parents[1];front=root/'frontend';base=sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1/pwa/'
def read(name):
 url=urllib.parse.urljoin(base,name)
 assert urllib.parse.urlsplit(url).netloc==urllib.parse.urlsplit(base).netloc
 with urllib.request.urlopen(url,timeout=15) as response:
  data=response.read();assert response.status==200 and response.headers.get('X-Astroberry-Pwa')=='simulation'
  assert 'no-cache' in response.headers.get('Cache-Control','');return data,response.headers
class Parser(HTMLParser):
 def __init__(self):super().__init__();self.refs=[]
 def handle_starttag(self,tag,attrs):
  attrs=dict(attrs)
  for key in ['src','href']:
   ref=attrs.get(key,'')
   if ref and not ref.startswith('#'):self.refs.append(ref)
html,headers=read('');assert html==(front/'index.html').read_bytes();parser=Parser();parser.feed(html.decode())
refs=set(parser.refs)
css=(front/'style.css').read_text(encoding='utf-8')
for match in re.findall(r'url\(([^)]+)\)',css):
 ref=match.strip().strip(chr(34)).strip(chr(39))
 if not ref.startswith(('data:','#')):refs.add(ref)
for ref in refs:
 data,headers=read(ref);path=urllib.parse.urlsplit(ref).path;assert hashlib.sha256(data).digest()==hashlib.sha256((front/path).read_bytes()).digest(),ref
data,headers=read('vendor/stellarium/stellarium-web-engine.wasm');assert headers.get_content_type()=='application/wasm' and data[:4]==b'\x00asm'
data,headers=read('vendor/stellarium/skydata/gaia16/READY.json');assert json.loads(data)['starCount']==84675941
m=json.loads((front/'vendor/stellarium/skydata/gaia16/manifest.json').read_text())
for i in [0,len(m['files'])//3,2*len(m['files'])//3,len(m['files'])-1]:
 item=m['files'][i];data,headers=read('vendor/stellarium/skydata/gaia16/'+item['path']);assert hashlib.sha256(data).hexdigest()==item['sha256']
for name in ['missing-asset-test.eph','.env','vendor/']:
 try:read(name);raise AssertionError('Caminho indevido acessivel: '+name)
 except urllib.error.HTTPError as error:assert error.code in [403,404]
data,headers=read('sw.js');assert headers.get('Service-Worker-Allowed')=='/pwa/'
print('PASS: HTML, '+str(len(refs))+' assets/fontes, MIME WASM, Gaia amostrado por hash, cache, 404 reais e escopo SW; somente HTTP estatico')

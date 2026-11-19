/* Servidor de fixture somente em loopback: contexto seguro padrão, sem alterar o Windows. */
'use strict';const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),{spawn,spawnSync}=require('node:child_process');
let regionAssets={};
if(process.env.ASTROBERRY_TEST_GAIA_REGION==='1'){
 const files=['Norder3/Dir0/Npix0.eph','Norder3/Dir0/Npix362.eph','Norder4/Dir0/Npix0.eph','Norder4/Dir0/Npix1448.eph',...[0,1,2,3,5792,5793,5794,5795].map(n=>'Norder5/Dir0/Npix'+n+'.eph')];
 const script='from pathlib import Path; import json,base64; p=Path.home()/"astro-catalog-build-20261118/frontend/vendor/stellarium/skydata/gaia16"; names='+JSON.stringify(files)+'; print(json.dumps({n:base64.b64encode((p/n).read_bytes()).decode() for n in names if (p/n).is_file()}))';
 const result=spawnSync('ssh',['-o','ConnectTimeout=8','Astroberry',"python3 -c '"+script.replaceAll("'","'\\''")+"'"],{windowsHide:true,encoding:'utf8',maxBuffer:16*1024*1024,timeout:60000});if(result.status!==0)throw Error(result.stderr||'Leitura da regiao falhou');regionAssets=JSON.parse(result.stdout);console.log('Fixture: tiles reais do Pi em memoria:',Object.keys(regionAssets).length);
}
let remoteActive=0;const remoteQueue=[];
function remoteAsset(name,res){
 const relative=name.slice('/pwa/vendor/stellarium/skydata/gaia16/'.length);
 if(process.env.ASTROBERRY_TEST_GAIA_REGION==='1'&&relative==='properties'){res.writeHead(200,{'Content-Type':'text/plain'});res.end('obs_title = gaia\nhips_order_min = 3\nhips_order = 8\nmax_vmag = 16\nmin_vmag = 12\ntype = stars\nhips_tile_format = eph\n');return;}
 if(process.env.ASTROBERRY_TEST_GAIA_REGION==='1'){res.writeHead(regionAssets[relative]?200:404);res.end(regionAssets[relative]?Buffer.from(regionAssets[relative],'base64'):'');return;}
 if(!/^(READY\.json|properties|Norder\d+\/Dir\d+\/Npix\d+\.eph)$/.test(relative)){res.writeHead(404);res.end();return;}
 // Test-only static reader. No daemon or backend on the Pi; no file saved here.
 const run=()=>{remoteActive++;let ended=false;const chunks=[];const child=spawn('ssh',['-o','ConnectTimeout=8','Astroberry','cat -- ~/astro-catalog-build-20261118/frontend/vendor/stellarium/skydata/gaia16/'+relative],{windowsHide:true,stdio:['ignore','pipe','pipe']});child.stdout.on('data',b=>chunks.push(b));child.stderr.resume();const timer=setTimeout(()=>child.kill(),20000);const done=code=>{if(ended)return;ended=true;clearTimeout(timer);res.writeHead(code===0?200:404,{'Content-Type':relative.endsWith('.json')?'application/json':'application/octet-stream'});res.end(code===0?Buffer.concat(chunks):'');remoteActive--;remoteQueue.shift()?.();};child.on('error',()=>done(1));child.on('exit',done);};
 if(remoteActive<4)run();else remoteQueue.push(run);
}
const root=path.resolve(__dirname,'../frontend');
const types={'.js':'application/javascript','.css':'text/css','.html':'text/html','.wasm':'application/wasm','.webp':'image/webp','.svg':'image/svg+xml','.ttf':'font/ttf','.jpg':'image/jpeg','.json':'application/json'};
const server=http.createServer((req,res)=>{try{const url=new URL(req.url,'http://localhost'),name=decodeURIComponent(url.pathname);if(!name.startsWith('/pwa/')){res.writeHead(404);res.end();return;}if(process.env.ASTROBERRY_GAIA_SSH==='1'&&name.startsWith('/pwa/vendor/stellarium/skydata/gaia16/')){remoteAsset(name,res);return;}const file=path.resolve(root,name.slice(5)||'index.html');if(!file.startsWith(root+path.sep)||!fs.existsSync(file)||!fs.statSync(file).isFile()){res.writeHead(404);res.end();return;}res.setHeader('Content-Type',types[path.extname(file)]||'application/octet-stream');fs.createReadStream(file).pipe(res);}catch{res.writeHead(400);res.end();}});
server.listen(0,'127.0.0.1',()=>{const port=server.address().port;const child=spawn(process.execPath,[path.join(__dirname,'verify-stellarium-browser.cjs')],{windowsHide:true,stdio:'inherit',env:{...process.env,ASTROBERRY_PREVIEW_URL:'http://127.0.0.1:'+port+'/pwa/'}});child.on('exit',code=>{server.close(()=>{process.exitCode=code||0;});server.closeAllConnections();});child.on('error',error=>{console.error(error);server.close();process.exitCode=1;});});

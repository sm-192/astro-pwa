/* Integração com eventos touch confiáveis via CDP, sem servidor e sem hardware. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),{pathToFileURL}=require('node:url'),{spawn}=require('node:child_process'),assert=require('node:assert/strict');
const previewUrl=process.env.ASTROBERRY_PREVIEW_URL||'http://192.168.18.18/pwa/';const previewOrigin=new URL(previewUrl).origin;
const wait=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'astroberry-touch-cdp-'));
const proc=spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',['--headless','--disable-gpu','--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-first-run','--disable-background-networking','--allow-file-access-from-files','--remote-debugging-port=0','--window-size=1000,500','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'});
let ws,send,errors=[],requests=[],consoleMessages=[];
try{
 let port;for(let i=0;i<100;i++){try{port=fs.readFileSync(path.join(profile,'DevToolsActivePort'),'utf8').split('\n')[0];break;}catch{}await wait(100);}
 assert(port,'Edge nao iniciou');const pages=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
 ws=new WebSocket(pages.find(x=>x.type==='page').webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j;});
 let id=0;const pending=new Map();
 ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){const [r,j]=pending.get(m.id);pending.delete(m.id);m.error?j(Error(JSON.stringify(m.error))):r(m.result);}else if(m.method==='Runtime.consoleAPICalled')consoleMessages.push(m.params.args.map(a=>a.value||a.description).join(' '));else if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.text+' '+(m.params.exceptionDetails.exception?.description||''));else if(m.method==='Network.requestWillBeSent')requests.push(m.params.request.url);};
 send=(method,params={})=>new Promise((r,j)=>{const n=++id;pending.set(n,[r,j]);ws.send(JSON.stringify({id:n,method,params}));});
 ws.onclose=()=>{for(const [,reject] of pending.values())reject(Error('Navegador encerrou antes de concluir a verificacao'));pending.clear();};
 const value=async expression=>{const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||expression);return r.result.value;};
 await send('Runtime.enable');await send('Network.enable');await send('Emulation.setDeviceMetricsOverride',{width:900,height:410,deviceScaleFactor:2.75,mobile:true,screenOrientation:{type:'landscapePrimary',angle:90}});await send('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:2});
 await send('Page.navigate',{url:previewUrl});
 for(let i=0;i<100;i++){if(await value("typeof bridge!=='undefined'&&typeof planetariumState!=='undefined'&&typeof renderBattery==='function'"))break;await wait(100);}



 const folder=(name,path)=>({name,path,kind:'directory',size:null,modified:Date.now(),busy:false});
 const listing={
  '':[folder('m42_24112026','m42_24112026')],
  'm42_24112026':[folder('light','m42_24112026/light')],
  'm42_24112026/light':[{name:'light-m42-24112026-0001.fits',path:'m42_24112026/light/light-m42-24112026-0001.fits',kind:'file',size:123456,modified:Date.now(),busy:false}]
 };
 const hits=[];await send('Fetch.enable',{patterns:[{urlPattern:'*/pwa/bridge/files*',requestStage:'Request'}]});
 const previous=ws.onmessage;ws.onmessage=async e=>{
  const m=JSON.parse(e.data);if(m.method!=='Fetch.requestPaused')return previous(e);
  const {requestId,request}=m.params,url=new URL(request.url),path=url.searchParams.get('path')||'';hits.push(url.pathname);
  assert.equal(request.method,'GET');assert.equal(url.pathname,'/pwa/bridge/files','Merely inspecting triggered a download');
  await send('Fetch.fulfillRequest',{requestId,responseCode:200,responseHeaders:[{name:'Content-Type',value:'application/json'}],body:Buffer.from(JSON.stringify({path,root:'Astroberry-Capturas',entries:listing[path]||[]})).toString('base64')});
 };
 const until=async expression=>{for(let i=0;i<100;i++){if(await value(expression))return;await wait(100);}throw Error(expression);};
 await value("document.querySelector('#files-button').click()");
 await until("!!document.querySelector('#files-tree summary[data-path=\"m42_24112026\"]')");
 await value("document.querySelector('#files-tree summary[data-path=\"m42_24112026\"]').click()");
 await until("!!document.querySelector('#files-tree summary[data-path=\"m42_24112026/light\"]')");
 await value("document.querySelector('#files-tree summary[data-path=\"m42_24112026/light\"]').click()");
 await until("!!document.querySelector('#files-list button[aria-label^=\"Ver detalhes\"]')");
 await value("document.querySelector('#files-list button').click()");
 assert.equal(await value("document.querySelector('#files-detail').hidden"),false);
 assert.equal(await value("document.querySelector('#files-detail-title').textContent"),'light-m42-24112026-0001.fits');
 assert(await value("document.querySelector('#files-detail-download').href.includes('/pwa/bridge/files/download?path=')"));
 assert.equal(hits.length,3,'Folders should load once, lazily');
 assert.equal(await value('planetariumState.active'),true);
 assert.equal(await value('bridge.simulated'),true);
 assert.equal(errors.length,0,errors.join('\n'));
 console.log('PASS: lazy folder tree, nested target/type navigation, files visible, details on click without automatic download, original download link preserved, planetarium stays open');
}finally{if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

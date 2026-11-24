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



 await value(`(async()=>{window.__realFetch=window.fetch;window.__base=await (await __realFetch('telemetry/ekos.json',{cache:'no-store'})).json();const name='QA camera <img src=x>',values=Object.fromEntries(Object.keys(EKOS_FIELDS).map(k=>[k,null]));Object.assign(values,{connected:true,sensorWidthPx:4752,sensorHeightPx:3168,pixelWidthUm:4.7,pixelHeightUm:4.7});window.__base.devices={known:true,names:[name]};window.__base.equipment=[{name,propertiesKnown:true,fields:['connected','sensorWidthPx','sensorHeightPx','pixelWidthUm','pixelHeightUm'],values}];window.fetch=(url,options)=>String(url).includes('telemetry/ekos.json')?Promise.resolve(new Response(JSON.stringify({...window.__base,observedAt:Date.now()}),{headers:{'Content-Type':'application/json'}})):__realFetch(url,options)})()`);
 const before=await value("JSON.stringify(profiles.list())"),activeBefore=await value("profiles.activeId");
 await value("document.querySelector('#connection-button').click()");await wait(150);
 assert.equal(await value("document.querySelectorAll('#ekos-values img').length"),0,"Nome virou HTML");
 await value("document.querySelector('#ekos-values details:last-of-type').open=true");await wait(6000);
 assert(await value("document.querySelector('#ekos-values details:last-of-type').open"),"Atualizacao recolheu detalhes");
 await value("document.querySelector('#ekos-values details:last-of-type button').click()");
 assert.equal(await value("document.querySelector('#profile-width').value"),"4752");
 assert(Math.abs(await value("document.querySelector('#profile-sensor-width').valueAsNumber")-22.3344)<1e-8);
 assert.equal(await value("JSON.stringify(profiles.list())"),before,"Criar rascunho salvou perfil");
 assert.equal(await value("profiles.activeId"),activeBefore,"Rascunho trocou perfil");
 assert(await value("document.querySelector('#profile-status').textContent.includes('Rascunho')"));
 await value("document.querySelector('#profile-cancel').click();document.querySelector('#options-button').click();document.querySelector('#option-profiles').click()");
 assert(await value("!!document.querySelector('#profile-form')"),"Evento click tratado como rascunho");
 assert.equal(await value("JSON.stringify(profiles.list())"),before);assert.equal(await value("targetSession.pointed"),null);
 assert.equal(errors.length,0,errors.join("\n"));
 console.log("PASS: fixture explicitamente simulada no navegador: sensor -> rascunho sem salvar/ativar, nomes como texto, detalhes persistem e menu permanece funcional");
}finally{if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

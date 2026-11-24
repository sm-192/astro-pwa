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



 const before=await value("JSON.stringify({counter:document.querySelector('#sequence-badge').textContent,exposure:state.exposure,captures:bridge.captureCount})");
 await value(`(async()=>{window.__realFetch=window.fetch;window.__base=await (await __realFetch('telemetry/ekos.json',{cache:'no-store'})).json();window.__base.capture={available:true,queueState:'Running',jobCount:2,consistent:true,activeJob:{id:0,total:10,completed:3,exposureSeconds:30,remainingSeconds:12,exposurePercent:60}};window.fetch=(url,options)=>String(url).includes('telemetry/ekos.json')?Promise.resolve(new Response(JSON.stringify({...window.__base,observedAt:Date.now()}),{headers:{'Content-Type':'application/json'}})):__realFetch(url,options)})()`);
 await value("document.querySelector('#connection-button').click()");await wait(200);
 assert(await value("document.querySelector('#ekos-values').textContent.includes('3/10')"),"Contagem observada nao apareceu");
 assert(await value("document.querySelector('#ekos-values').textContent.includes('60.0%')"));
 assert.equal(await value("JSON.stringify({counter:document.querySelector('#sequence-badge').textContent,exposure:state.exposure,captures:bridge.captureCount})"),before,"Telemetria sobrescreveu simulacao");
 await value("__base.capture.consistent=false;__base.capture.activeJob=null;document.querySelector('#ekos-refresh').click()");await wait(200);
 assert(!await value("document.querySelector('#ekos-values').textContent.includes('3/10')"));
 assert(await value("document.querySelector('#ekos-values').textContent.includes('Leitura incompleta')"));
 await value("__base.capture={available:false,queueState:null,jobCount:null,consistent:null,activeJob:null};document.querySelector('#ekos-refresh').click()");await wait(200);
 assert(await value("document.querySelector('#ekos-values').textContent.includes('Aguardando Ekos pronto')"));
 assert.equal(await value("targetSession.pointed"),null);assert(await value("bridge.simulated"));assert.equal(errors.length,0,errors.join("\n"));
 console.log("PASS: fixture somente no navegador: fila observada 3/10 e exposicao; simulacao preservada; mudanca de fila e ausencia de camera tratadas sem inventar leituras");
}finally{if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

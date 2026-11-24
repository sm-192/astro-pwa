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


 await value("document.querySelector('#connection-button').click()");
 for(let i=0;i<100;i++){if(await value("document.querySelector('#ekos-values')?.children.length>0"))break;await wait(100);}
 console.log("PAINEL",await value("document.querySelector('#ekos-summary').textContent"),await value("document.querySelector('#ekos-values').textContent"));
 assert(await value("document.querySelector('#ekos-values').children.length>0"),"Telemetria nao apareceu");
 assert(await value("bridge.simulated===true"),"Comandos deixaram de ser simulados");
 assert.equal(await value("targetSession.pointed"),null,"Abrir telemetria fez GoTo");
 await value("document.querySelector('#ekos-refresh').click();document.querySelector('#ekos-refresh').click()");await wait(1000);
 assert(await value("document.querySelector('#ekos-values').children.length>0"),"Atualizacoes concorrentes perderam estado");
 const first=await value("(async()=>{const r=await fetch('telemetry/ekos.json',{cache:'no-store'});return (await r.json()).observedAt})()");await wait(6500);
 const last=await value("(async()=>{const r=await fetch('telemetry/ekos.json',{cache:'no-store'});return (await r.json()).observedAt})()");assert(last>first,"Coletor nao atualizou");
 await value("document.querySelector('#utility-close').click()");await wait(1000);const count=requests.filter(u=>u.includes('telemetry/ekos.json')).length;await wait(6000);assert.equal(requests.filter(u=>u.includes('telemetry/ekos.json')).length,count,"Polling continuou apos fechar painel");
 assert(!requests.some(u=>/^https?:/.test(u)&&new URL(u).origin!==previewOrigin));assert.equal(errors.length,0,errors.join("\n"));
 console.log("PASS: painel movel, telemetria atualizada, concorrencia, polling interrompido, MockBridge preservado, sem recursos externos");
}finally{if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

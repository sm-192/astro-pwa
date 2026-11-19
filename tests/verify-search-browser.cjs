/* Integração com eventos touch confiáveis via CDP, sem servidor e sem hardware. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),{pathToFileURL}=require('node:url'),{spawn}=require('node:child_process'),assert=require('node:assert/strict');
const previewUrl=process.env.ASTROBERRY_PREVIEW_URL||'http://192.168.18.8:8766/pwa/';const previewOrigin=new URL(previewUrl).origin;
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

 await value("document.querySelector('#atlas-button').click()");
 for(let i=0;i<200;i++){if(await value("stellariumState.active"))break;await wait(100);}
 assert(await value("stellariumState.active"),"Motor nao iniciou");
 for(const width of [900,720]){
 await send("Emulation.setDeviceMetricsOverride",{width,height:410,deviceScaleFactor:2.75,mobile:true,screenOrientation:{type:"landscapePrimary",angle:90}});
 for(const query of ["M42","NGC 7000","Sirius"]){
 await value(`document.querySelector('#sky-search').value=${JSON.stringify(query)};skySearch()`);await wait(100);
 const hit=await value("(()=>{const l=document.querySelector('#sky-search-results'),b=l.querySelector('button'),r=b?.getBoundingClientRect();return {count:l.children.length,text:l.textContent,hit:r&&document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('button')===b}})()");
 console.log(query,hit);assert(hit.hit,"Resultado invisivel ou interceptado: "+query);
 const point=await value("(()=>{const r=document.querySelector('#sky-search-results button').getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()");
 await send("Input.dispatchTouchEvent",{type:"touchStart",touchPoints:[{...point,id:0}]});await send("Input.dispatchTouchEvent",{type:"touchEnd",touchPoints:[]});await wait(80);
 assert(await value("!!planetariumState.preview"),"Resultado nao selecionou preview");
 assert.equal(await value("targetSession.selected"),null,"Busca alterou sessao");
 assert.equal(await value("targetSession.pointed"),null,"Busca executou GoTo");
 }
 }
 await value("document.querySelector('#sky-search').value='zzzzunknownzz';skySearch()");assert(await value("document.querySelector('#sky-search-results').textContent.includes('Nenhum alvo')"));
 await value("document.querySelector('#sky-search').value='';skySearch()");assert(await value("document.querySelector('#sky-search-results').hidden"));
 assert.equal(errors.length,0,errors.join("\n"));console.log("PASS: busca visivel e selecionavel no Pi, sem GoTo");
}finally{if(ws&&ws.readyState===1){try{await send('Browser.close');}catch{}ws.close();}else proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

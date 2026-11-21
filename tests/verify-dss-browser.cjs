/* Integração com eventos touch confiáveis via CDP, sem servidor e sem hardware. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),{pathToFileURL}=require('node:url'),{spawn}=require('node:child_process'),assert=require('node:assert/strict');
const previewUrl=process.env.ASTROBERRY_PREVIEW_URL||'http://192.168.18.18/pwa/';const previewOrigin=new URL(previewUrl).origin;
const wait=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'astroberry-touch-cdp-'));
const proc=spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',['--headless','--disable-gpu','--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-first-run','--disable-background-networking','--allow-file-access-from-files','--remote-debugging-port=0','--window-size=1000,500','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'});
let ws,send,errors=[],requests=[],consoleMessages=[],responses=[];
try{
 let port;for(let i=0;i<100;i++){try{port=fs.readFileSync(path.join(profile,'DevToolsActivePort'),'utf8').split('\n')[0];break;}catch{}await wait(100);}
 assert(port,'Edge nao iniciou');const pages=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
 ws=new WebSocket(pages.find(x=>x.type==='page').webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j;});
 let id=0;const pending=new Map();
 ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){const [r,j]=pending.get(m.id);pending.delete(m.id);m.error?j(Error(JSON.stringify(m.error))):r(m.result);}else if(m.method==='Runtime.consoleAPICalled')consoleMessages.push(m.params.args.map(a=>a.value||a.description).join(' '));else if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.text+' '+(m.params.exceptionDetails.exception?.description||''));else if(m.method==='Network.responseReceived')responses.push(m.params.response);else if(m.method==='Network.requestWillBeSent')requests.push(m.params.request.url);};
 send=(method,params={})=>new Promise((r,j)=>{const n=++id;pending.set(n,[r,j]);ws.send(JSON.stringify({id:n,method,params}));});
 ws.onclose=()=>{for(const [,reject] of pending.values())reject(Error('Navegador encerrou antes de concluir a verificacao'));pending.clear();};
 const value=async expression=>{const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||expression);return r.result.value;};
 await send('Runtime.enable');await send('Network.enable');await send('Emulation.setDeviceMetricsOverride',{width:900,height:410,deviceScaleFactor:2.75,mobile:true,screenOrientation:{type:'landscapePrimary',angle:90}});await send('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:2});
 await send('Page.navigate',{url:previewUrl});
 for(let i=0;i<100;i++){if(await value("typeof bridge!=='undefined'&&typeof planetariumState!=='undefined'&&typeof renderBattery==='function'"))break;await wait(100);}

 await value("document.querySelector('#atlas-button').click()");
 for(let i=0;i<200;i++){if(await value("stellariumState.active"))break;await wait(100);}
 assert(await value("stellariumState.active"),"Motor nao iniciou");

 assert.equal(await value("document.querySelector('#stellarium-canvas').width"),2475);
 const order=Number(process.env.DSS_EXPECT_ORDER||7),out=process.env.ASTROBERRY_QA_OUTPUT||os.tmpdir();fs.mkdirSync(out,{recursive:true});
 for(const target of ["M42","IC4604","M31"]){
 const begin=responses.length;
 await value(`(()=>{const v=planetariumState.view,m=stellariumState.renderer.module;m.core.time_speed=0;previewSkyObject(atlasCatalog.resolve(${JSON.stringify(target)}));centerPlanetariumTarget(planetariumState.preview);stellariumState.renderer.setHorizontalFov(v,.75);v.readNative();document.querySelector('#sky-object-close').click();requestSkyDraw()})()`);
 for(let i=0;i<300;i++){if(responses.slice(begin).some(r=>r.url.includes("/surveys/dss/Norder"+order+"/")&&r.status===200))break;await wait(100);}
 await wait(4000);
 const tiles=responses.slice(begin).filter(r=>r.url.includes("/surveys/dss/Norder"+order+"/")&&r.status===200);if(!tiles.length)console.log("DSS diagnostics",responses.slice(begin).filter(r=>r.url.includes("/surveys/dss/")).map(r=>({url:r.url,status:r.status})));assert(tiles.length,"Nao carregou DSS ordem "+order+" para "+target);
 const image=await send("Page.captureScreenshot",{format:"png"});fs.writeFileSync(path.join(out,`dss-${target}-order${order}.png`),Buffer.from(image.data,"base64"));
 console.log(target,tiles.length,"texturas DSS ordem",order,"recebidas do Pi");
 }
 assert.equal(errors.length,0,errors.join("\n"));
 assert(!requests.some(u=>/^https?:/.test(u)&&new URL(u).origin!==previewOrigin),"Recurso externo em runtime");
 assert.equal(await value("targetSession.pointed"),null,"Inspecao executou GoTo");
 console.log("PASS: texturas detalhadas, canvas denso e runtime local; fotos em",out);
}finally{if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

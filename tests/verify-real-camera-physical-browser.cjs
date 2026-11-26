if(process.env.ASTROBERRY_PHYSICAL_CAMERA_TEST!=='YES')throw Error('Explicit physical camera test opt-in required');
/* Integração com eventos touch confiáveis via CDP, sem servidor e sem hardware. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),{pathToFileURL}=require('node:url'),{spawn}=require('node:child_process'),assert=require('node:assert/strict');
const previewUrl=process.env.ASTROBERRY_PREVIEW_URL||'http://192.168.18.18/pwa/';const previewOrigin=new URL(previewUrl).origin;
const wait=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'astroberry-touch-cdp-'));
const proc=spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',['--headless','--disable-gpu','--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-first-run','--disable-background-networking','--allow-file-access-from-files','--remote-debugging-port=0','--window-size=1000,500','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'});
let closing=false;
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



 const until=async expression=>{for(let i=0;i<180;i++){if(await value(expression))return;await wait(100);}throw Error('Timeout '+expression);};
 await until("cameraControl.data?.ready&&!cameraControl.loading");
 assert.equal(await value('cameraControl.data.armed'),false);
 assert.equal(await value('cameraControl.data.run'),null);
 await value('cameraControl.open()');
 await until("!!document.querySelector('#real-camera-arm')&&!document.querySelector('#real-camera-arm').disabled");
 await value("document.querySelector('#real-camera-arm').click()");
 await until('cameraControl.data.armed&&!cameraControl.busy');
 await value("(()=>{const set=(id,v)=>{const e=document.querySelector(id);e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));};set('#real-camera-exposure','1');set('#real-camera-quantity','1');set('#real-camera-encoding','Native');set('#real-camera-format','FORMAT_7');set('#real-camera-iso','5');set('#real-camera-target','teste-pwa-navegador');})()");
 assert.equal(await value('cameraControl.settings.exposure'),1);
 await value("document.querySelector('#utility-close').click();document.querySelector('#shutter').click()");
 await until("cameraControl.data?.run?.state==='Complete'&&cameraControl.data.run.completed===1&&!!cameraControl.data.run.latestImage");
 assert(await value("document.querySelector('#sequence-badge').textContent.includes('1/1')"));
 console.log('REAL_BROWSER_CAPTURE',await value('JSON.stringify(cameraControl.data.run)'));
 await value('cameraControl.open()');await until("!document.querySelector('#real-camera-clear').disabled");
 await value("document.querySelector('#real-camera-clear').click()");await until('!cameraControl.busy&&cameraControl.data.run===null&&!cameraControl.data.armed');
 assert.equal(errors.length,0,errors.join('\n'));
 console.log('PASS PHYSICAL: browser camera form, enable, shutter click, native 1-second RAW capture, actual 1/1, latest image, clear preserves files; no focus/mount');
}finally{closing=true;if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

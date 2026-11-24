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



 for(let i=0;i<150;i++){if(await value('stellariumState.active'))break;await wait(100);}
 assert.equal(await value('planetariumState.active'),true,'Home did not open planetarium');
 assert.equal(await value('stellariumState.active'),true,'Native Stellarium did not load');
 assert.equal(await value("document.querySelector('#stage').getBoundingClientRect().top"),0);
 assert.equal(await value("document.querySelector('#planetarium-canvas').clientHeight"),410);
 assert.equal(await value("document.querySelector('#shutter svg').getAttribute('viewBox')"),'0 0 60 60');
 const touch=(type,a)=>send('Input.dispatchTouchEvent',{type,touchPoints:a.map(([id,x,y])=>({id,x,y,radiusX:3,radiusY:3,force:1}))});
 async function navigate(button){
  await value(`document.querySelector('${button}').click()`);await wait(150);
  assert.equal(await value("document.elementFromPoint(300,240).id"),'planetarium-canvas','Floating panel shielded the sky');
  const before=await value('({ra:planetariumState.view.ra,dec:planetariumState.view.dec,fov:planetariumState.view.fov,angle:rotation.desiredAngle})');
  await touch('touchStart',[[1,180,225]]);for(const [x,y] of [[210,230],[240,240],[275,250]])await touch('touchMove',[[1,x,y]]);await touch('touchEnd',[]);await wait(250);
  const after=await value('({ra:planetariumState.view.ra,dec:planetariumState.view.dec,fov:planetariumState.view.fov,angle:rotation.desiredAngle})');
  assert(Math.abs(after.ra-before.ra)+Math.abs(after.dec-before.dec)>.01,'Pan blocked with '+button);
  await touch('touchStart',[[1,260,240],[2,340,240]]);
  for(const n of [20,40,60])await touch('touchMove',[[1,260-n,240],[2,340+n,240]]);
  await touch('touchEnd',[]);await wait(250);
  assert(await value('planetariumState.view.fov')<after.fov,'Pinch blocked with '+button);
  assert.equal(await value('rotation.desiredAngle'),before.angle,'Navigating changed field rotation');
  assert(Math.abs(await value('visualViewport.scale')-1)<.02,'Pinch zoomed entire page');
 }
 await navigate('#rotator-button');await value('closeFraming()');await navigate('#focus-button');
 await value("document.querySelector('#utility-close').click();document.querySelector('#files-button').click()");
 for(let i=0;i<100;i++){if(await value("document.querySelector('#files-status').textContent!=='Lendo pastas de captura'+String.fromCharCode(8230)"))break;await wait(100);}
 assert(await value("document.querySelector('#files-path').textContent.startsWith('~/Astroberry-Capturas/')"));
 assert.equal(await value('planetariumState.active'),true,'Opening folders left planetarium');
 await send('Page.captureScreenshot',{format:'png'}).then(r=>fs.writeFileSync(path.join(os.tmpdir(),'home-floating-qa.png'),Buffer.from(r.data,'base64')));
 assert(!requests.some(u=>/^https?:/.test(u)&&new URL(u).origin!==previewOrigin));assert.equal(errors.length,0,errors.join('\n'));
 console.log('PASS: native planetarium home/full viewport, restored shutter, real touch pan/pinch with rotator and focus open, page scale1, field angle preserved, capture folders accessible, no external assets');
}finally{if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

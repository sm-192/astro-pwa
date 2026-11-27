if(process.env.ASTROBERRY_PHYSICAL_CAMERA_TEST!=='YES')throw Error('Explicit physical camera test opt-in required');
/* PHYSICAL Live View validation. Requires explicit opt-in and a connected camera. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),{pathToFileURL}=require('node:url'),{spawn}=require('node:child_process'),assert=require('node:assert/strict');
const previewUrl=process.env.ASTROBERRY_PREVIEW_URL||'http://192.168.18.18/pwa/';const previewOrigin=new URL(previewUrl).origin;
const wait=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'astroberry-touch-cdp-'));
const proc=spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',['--headless','--disable-gpu','--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-first-run','--disable-background-networking','--allow-file-access-from-files','--remote-debugging-port=0','--window-size=1000,500','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'});
let closing=false;
let ws,send,errors=[],requests=[],consoleMessages=[];const streamRequests=new Set();let streamBytes=0;
try{
 let port;for(let i=0;i<100;i++){try{port=fs.readFileSync(path.join(profile,'DevToolsActivePort'),'utf8').split('\n')[0];break;}catch{}await wait(100);}
 assert(port,'Edge nao iniciou');const pages=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
 ws=new WebSocket(pages.find(x=>x.type==='page').webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j;});
 let id=0;const pending=new Map();
 ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){const [r,j]=pending.get(m.id);pending.delete(m.id);m.error?j(Error(JSON.stringify(m.error))):r(m.result);}else if(m.method==='Runtime.consoleAPICalled')consoleMessages.push(m.params.args.map(a=>a.value||a.description).join(' '));else if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.text+' '+(m.params.exceptionDetails.exception?.description||''));else if(m.method==='Network.requestWillBeSent'){requests.push(m.params.request.url);if(m.params.request.url.includes('/camera/live/stream'))streamRequests.add(m.params.requestId);}else if(m.method==='Network.dataReceived'&&streamRequests.has(m.params.requestId))streamBytes+=m.params.dataLength;};
 send=(method,params={})=>new Promise((r,j)=>{const n=++id;pending.set(n,[r,j]);ws.send(JSON.stringify({id:n,method,params}));});
 ws.onclose=()=>{for(const [,reject] of pending.values())reject(Error('Navegador encerrou antes de concluir a verificacao'));pending.clear();};
 const value=async expression=>{const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||expression);return r.result.value;};
 await send('Runtime.enable');await send('Network.enable');await send('Emulation.setDeviceMetricsOverride',{width:900,height:410,deviceScaleFactor:2.75,mobile:true,screenOrientation:{type:'landscapePrimary',angle:90}});await send('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:2});
 await send('Page.navigate',{url:previewUrl});
 for(let i=0;i<100;i++){if(await value("typeof bridge!=='undefined'&&typeof planetariumState!=='undefined'&&typeof renderBattery==='function'"))break;await wait(100);}




 const until=async expression=>{for(let i=0;i<200;i++){if(await value(expression))return;await wait(100);}throw Error('Timeout '+expression);};
 await until('cameraControl.data?.ready&&!cameraControl.loading');
 assert.equal(await value('cameraControl.data.armed'),false);assert.equal(await value('cameraControl.data.run'),null);
 const originalLiveSettings=await value('({limit:cameraControl.data.capabilities.previewFpsLimit?.value,encoder:cameraControl.data.capabilities.liveEncoder})');
 await value("document.querySelector('#capture-mode').click()");await until("!!document.querySelector('#real-camera-arm')");
 assert.equal(await value('cameraControl.data.live.owned'),false);
 await value("document.querySelector('#real-camera-arm').click()");await until('cameraControl.data.armed&&!cameraControl.busy');
 if(process.env.ASTROBERRY_PHYSICAL_PREVIEW_PATH){
  await value('imagePreviewUI.show('+JSON.stringify(process.env.ASTROBERRY_PHYSICAL_PREVIEW_PATH)+')');
  await until("document.querySelector('#stage').classList.contains('capture-preview-mode')&&document.querySelector('#capture-preview-image').naturalWidth>0");
 }
 await value("document.querySelector('#utility-close').click();document.querySelector('#capture-mode').click()");
 await until("cameraControl.data.live.owned&&!cameraControl.busy&&!document.querySelector('#live-image').hidden&&document.querySelector('#live-image').naturalWidth>0");
 const first=await value("document.querySelector('#live-status').textContent"),firstBytes=streamBytes;await wait(1800);
 assert(streamBytes>firstBytes,'Continuous MJPEG bytes did not advance in browser');
 console.log('REAL_MJPEG_BROWSER_BYTES',streamBytes-firstBytes,'in 1.8 seconds');
 assert.notEqual(await value("document.querySelector('#live-status').textContent"),first,'Live frame sequence did not advance');
 console.log('REAL_LIVE_IMAGE',await value("JSON.stringify({width:document.querySelector('#live-image').naturalWidth,height:document.querySelector('#live-image').naturalHeight,status:document.querySelector('#live-status').textContent})"));
 if(process.env.ASTROBERRY_MIN_LIVE_FPS){const minimum=Number(process.env.ASTROBERRY_MIN_LIVE_FPS);await wait(2000);const status=await (await fetch(previewOrigin+'/pwa/bridge/camera/live/status')).json();assert(status.active&&status.fps>=minimum,JSON.stringify(status));console.log('REAL_MJPEG_MINIMUM_FPS',minimum,'MEASURED',status.fps);}
 assert(await value("document.querySelector('#live-image').naturalWidth>0&&document.querySelector('#live-image').naturalHeight>0"));
 if(await value('cameraControl.data.capabilities.liveZoom?.length>0')){
  for(const zoom of [5,10,1]){
   await value("document.querySelector('[data-live-zoom=\""+zoom+"\"]').click()");
   await until('!cameraControl.busy&&cameraControl.data.live.zoom==='+zoom);
   const previous=await value("document.querySelector('#live-status').textContent");await wait(1000);
   await until("document.querySelector('#live-status').textContent!=="+JSON.stringify(previous)+"&&!document.querySelector('#live-image').hidden");
   console.log('REAL_NATIVE_ZOOM',zoom,await value("JSON.stringify({width:document.querySelector('#live-image').naturalWidth,height:document.querySelector('#live-image').naturalHeight,status:document.querySelector('#live-status').textContent})"));
  }
 }
 assert.equal(await value("document.querySelector('#shutter').disabled"),true);
 assert.equal(await value("document.querySelector('#stage').classList.contains('capture-preview-mode')"),false,'Still image covered live stream');
 assert.equal(await value("document.querySelector('#capture-mode').getAttribute('aria-pressed')"),'true');
 await value("document.querySelector('#capture-mode').click()");await until('!cameraControl.busy&&!cameraControl.data.live.owned&&!cameraControl.data.live.active&&planetariumState.active');
 assert.deepEqual(await value('({limit:cameraControl.data.capabilities.previewFpsLimit?.value,encoder:cameraControl.data.capabilities.liveEncoder})'),originalLiveSettings,'Live settings were not restored');
 await value("document.querySelector('#capture-mode').click()");await until("cameraControl.data.live.owned&&!cameraControl.busy&&!document.querySelector('#live-image').hidden");
 await value("document.querySelector('#atlas-button').click()");await until('!cameraControl.busy&&!cameraControl.data.live.owned&&!cameraControl.data.live.active&&planetariumState.active');
 await value("document.querySelector('#capture-mode').click()");await until('cameraControl.data.live.owned&&!cameraControl.busy');
 await value("Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))");
 await until('!cameraControl.busy&&!cameraControl.data.live.owned&&!cameraControl.data.live.active');await value('delete document.hidden');
 await value("document.querySelector('#capture-mode').click()");await until("cameraControl.data.live.owned&&!cameraControl.busy&&!document.querySelector('#live-image').hidden");
 // Disconnect this browser's network only; no page-exit stop can mask watchdog behavior.
 await send('Network.emulateNetworkConditions',{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
 // Abort the already open image connection too; no camera stop POST or visibility event.
 await value("document.querySelector('#live-image').removeAttribute('src')");
 let stopped=false;
 const cameraURL=previewOrigin+'/pwa/bridge/camera';
 for(let i=0;i<27;i++){
  const d=await (await fetch(cameraURL,{cache:'no-store'})).json();
  if(d.live&&!d.live.owned&&!d.live.active){assert.equal(d.live.error,'live-expired');stopped=true;console.log('REAL_WATCHDOG_STOP',i,'seconds',d.live.error);break;}
  await wait(1000);
 }
 assert(stopped,'Stream continued after the browser stopped requesting frames');
 await send('Network.emulateNetworkConditions',{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
 await value('cameraControl.refresh()');await until('!cameraControl.failure&&!cameraControl.data.live.owned');
 await value("document.querySelector('#capture-mode').click()");await until("cameraControl.data.live.owned&&!cameraControl.busy&&!document.querySelector('#live-image').hidden&&document.querySelector('#live-image').naturalWidth>0");
 await value("document.querySelector('#capture-mode').click()");await until('!cameraControl.busy&&!cameraControl.data.live.owned&&!cameraControl.data.live.active');
 assert.equal(errors.length,0,errors.join('\n'));
 console.log('PASS PHYSICAL: Live View button, enable, real advancing JPEG frames, shutter exclusion, stop, restart, planetarium, background stop, disconnect watchdog; no focus/mount');
}finally{
 closing=true;
 // Always end only this PWA-owned stream and release the camera; never capture.
 try{
  const url=previewOrigin+'/pwa/bridge/camera';let d;
  for(let i=0;i<20;i++){const result=await fetch(url,{cache:'no-store',signal:AbortSignal.timeout(12000)});const candidate=await result.json();if(result.ok&&candidate.live&&typeof candidate.armed==='boolean'){d=candidate;break;}await wait(500);}
  assert(d,'Cleanup could not read a confirmed camera state');
  const post=async action=>{const r=await fetch(url+'/'+action,{method:'POST',headers:{Origin:previewOrigin,'Content-Type':'application/json','X-Astroberry-CSRF':d.csrf},body:JSON.stringify({requestId:crypto.randomUUID(),camera:d.camera})});if(!r.ok)throw Error('Cleanup '+action+' '+r.status);};
  if(d.live?.owned)await post('live-stop');
  if(d.armed&&!d.run)await post('release');
 }catch(error){console.error('Physical cleanup needs verification:',error.message);process.exitCode=1;}
 if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();
}
})().catch(e=>{console.error(e);process.exitCode=1;});

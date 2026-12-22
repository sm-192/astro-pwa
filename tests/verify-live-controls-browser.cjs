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

 const jpeg="/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAgADADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCnRRRXzJ8EFFFFABRRRQAUUUUAFFFFABRRRQB//9k=";
 const cam={schemaVersion:1,source:'ekos-camera',simulated:false,ready:true,armed:false,csrf:'fixture-token',camera:'Camera fixture',cameras:['Camera fixture'],run:null,error:null,pendingCommand:null,queueState:'Idle',capabilities:{liveView:true,liveZoom:[1,5,10],exposureBusy:false,exposure:{min:.001,max:3600},frameTypes:['LIGHT'],iso:[],formats:[{id:'RAW',label:'RAW',selected:true}],encodings:[{id:'FITS',label:'FITS'},{id:'Native',label:'Native'}],controls:{}},live:{active:false,owned:false,supported:true,sequence:0,error:null,zoom:1}};
 const calls=[];let frame=0;
 await send('Fetch.enable',{patterns:[{urlPattern:'*/pwa/bridge/*',requestStage:'Request'},{urlPattern:'*/pwa/live-ui.js*',requestStage:'Request'}]});
 const previous=ws.onmessage;ws.onmessage=async e=>{
  const m=JSON.parse(e.data);if(m.method!=='Fetch.requestPaused')return previous(e);
  const {requestId,request}=m.params,url=new URL(request.url);calls.push({path:url.pathname,method:request.method,query:url.search});let data={},type='application/json',body,extra=[];
  if(request.method==='GET'){
   if(url.pathname.endsWith('/live-ui.js')){type='application/javascript';body=fs.readFileSync(path.resolve(__dirname,'../frontend/live-ui.js')).toString('base64');}
   else if(url.pathname.endsWith('/camera'))data=cam;
   else if(url.pathname.endsWith('/mount'))data={schemaVersion:1,source:'ekos-mount',simulated:false,ready:false,armed:false,csrf:'fixture-token',state:'idle'};
   else if(url.pathname.endsWith('/camera/live/status')){frame++;data={active:cam.live.active,sequence:frame,frameTime:Date.now(),frameAgeMs:5,fps:30,error:null};}
   else if(url.pathname.endsWith('/camera/live/stream')){type='multipart/x-mixed-replace; boundary=astroberry-frame';const image=Buffer.from(jpeg,'base64');body=Buffer.concat([Buffer.from('--astroberry-frame\r\nContent-Type: image/jpeg\r\nContent-Length: '+image.length+'\r\n\r\n'),image,Buffer.from('\r\n--astroberry-frame--\r\n')]).toString('base64');}
   else if(url.pathname.endsWith('/files/image-info'))data={path:'fixture.cr2',name:'fixture.cr2',format:'CR2',width:48,height:32,histogram:Array(64).fill(10)};
   else if(url.pathname.endsWith('/files/preview')){type='image/jpeg';body=jpeg;}
  }else{
   assert.equal(request.headers['X-Astroberry-CSRF']||request.headers['x-astroberry-csrf'],'fixture-token');
   if(url.pathname.endsWith('/camera/arm'))cam.armed=true;
   else if(url.pathname.endsWith('/camera/recover')){assert.equal(JSON.parse(request.postData).sessionId,cam.recovery.id);cam.recovery.canRecover=false;cam.run={state:'Complete',completed:1,total:1,saved:1,exposure:60,remaining:0,frameType:'LIGHT',directory:'fixture',latestImage:'fixture.cr2'};data.settings={exposure:60,quantity:1,frameType:'LIGHT',target:'m42',encoding:'Native'};}
   else if(url.pathname.endsWith('/camera/live-start')){assert(cam.armed&&!cam.run&&!cam.live.active);cam.live.active=cam.live.owned=true;frame=0;}
   else if(url.pathname.endsWith('/camera/live-stop')){cam.live.active=cam.live.owned=false;cam.live.zoom=1;}
   else if(url.pathname.endsWith('/camera/live-zoom')){const payload=JSON.parse(request.postData);assert([1,5,10].includes(payload.zoom));assert(cam.live.owned);cam.live.zoom=payload.zoom;}
   else throw Error('Unexpected command '+url.pathname);
   data={...data,ok:true};
  }
  try{await send('Fetch.fulfillRequest',{requestId,responseCode:200,responseHeaders:[{name:'Content-Type',value:type},...extra],body:body||Buffer.from(JSON.stringify(data)).toString('base64')});}catch(error){if(!closing)throw error;}
 };
 const until=async expression=>{for(let i=0;i<150;i++){if(await value(expression))return;await wait(100);}throw Error('Timeout '+expression);};
 await send('Page.navigate',{url:previewUrl});await until('typeof cameraControl!==\'undefined\'&&cameraControl.data?.ready&&!cameraControl.loading');
 assert.equal(await value("document.querySelector('#capture-mode').textContent"),'Live View');
 await value("document.querySelector('#capture-mode').click()");await until("!!document.querySelector('#real-camera-arm')");
 assert.equal(calls.filter(c=>c.method==='POST').length,0,'Unarmed live button sent a command');
 assert.equal(await value('cameraControl.settings.encoding'),'Native','A RAW camera should initially preserve the original');
 await value("document.querySelector('#real-camera-encoding').value='FITS';document.querySelector('#real-camera-encoding').dispatchEvent(new Event('input',{bubbles:true}))");await value('cameraControl.refresh()');assert.equal(await value('cameraControl.settings.encoding'),'FITS','Preserve explicit format choice');
 cam.recovery={id:'fixture-session',directory:'m42_26112026/light/fixture',canRecover:true,stage:'started'};
 await value('cameraControl.refresh()');await until('cameraControl.data.recovery?.canRecover===true');
 assert.equal(await value("document.querySelector('#real-camera-arm').disabled"),true);
 const recoveryPosts=calls.filter(c=>c.method==='POST').length;
 await value("document.querySelector('#real-camera-recover').click()");await until('!cameraControl.busy&&cameraControl.data.run?.state==="Complete"');
 assert.equal(await value('cameraControl.data.armed'),false,'Recovery must never rearm automatically');
 assert.equal(calls.filter(c=>c.method==='POST').length,recoveryPosts+1,'Recovery sent an extra hardware command');
 cam.run=null;cam.recovery.canRecover=false;cam.recovery.stage='cleared';await value('cameraControl.refresh()');await until('cameraControl.data.run===null');
 cam.run={state:'Running',completed:0,total:1,exposure:60,remaining:50};await value('cameraControl.refresh()');
 assert.equal(await value("document.querySelector('#capture-mode').disabled"),true);
 cam.run=null;await value('cameraControl.refresh()');await value("document.querySelector('#real-camera-arm').click()");await until('cameraControl.data.armed&&!cameraControl.busy');
 cam.storage={freeBytes:1024,reserveBytes:268435456,canStart:false,error:null};
 await value('cameraControl.refresh()');await until('cameraControl.data.storage?.canStart===false');
 assert.equal(await value("document.querySelector('#real-camera-start').disabled"),true);
 assert.equal(await value("document.querySelector('#shutter').disabled"),true);
 cam.run={state:'Running',completed:0,total:1,exposure:60,remaining:40,frameType:'LIGHT'};
 await value('cameraControl.refresh()');await until('cameraControl.data.run?.state==="Running"');
 assert.equal(await value("document.querySelector('#real-camera-abort').disabled"),false);
 cam.run.state='Paused';await value('cameraControl.refresh()');await until('cameraControl.data.run?.state==="Paused"');
 assert.equal(await value("document.querySelector('#real-camera-pause').disabled"),true,'Low disk must block resume');
 cam.storage={freeBytes:17179869184,reserveBytes:268435456,canStart:true,error:null};
 const completeCaps=cam.capabilities;cam.capabilities=null;cam.capabilitiesPending=true;cam.warning='camera-capabilities-unavailable';
 cam.run={state:'Running',completed:1,total:3,exposure:60,remaining:40,frameType:'LIGHT',saved:1,directory:'fixture'};
 await value('cameraControl.refresh()');await until('cameraControl.data.capabilitiesPending===true');
 assert.equal(await value("document.querySelector('#sequence-badge').hidden"),false);
 assert.equal(await value("document.querySelector('#real-camera-start').disabled"),true);
 assert.equal(await value("document.querySelector('#real-camera-abort').disabled"),false,'A verified own exposure must remain stoppable');
 assert.equal(await value("document.querySelector('#real-camera-status').textContent.includes('temporariamente')"),true);
 cam.capabilities=completeCaps;cam.capabilitiesPending=false;cam.warning=null;cam.run={state:'Complete',completed:3,total:3,saved:1,exposure:60,remaining:0,frameType:'LIGHT',directory:'fixture',latestImage:'fixture.cr2'};
 await value('cameraControl.refresh()');await until('cameraControl.data.run?.state==="Complete"');
 assert.equal(await value("document.querySelector('#real-camera-run').textContent.includes('1/3 confirmados no Pi')"),true);
 assert.equal(await value("document.querySelector('#real-camera-run').textContent.includes('ainda n')"),true,'Warn even if only some files are present');
 cam.run=null;await value('cameraControl.refresh()');await until('cameraControl.data.run===null&&!cameraControl.busy');

 await value("imagePreviewUI.show('fixture.cr2')");await until("document.querySelector('#stage').classList.contains('capture-preview-mode')&&document.querySelector('#capture-preview-image').naturalWidth===48");
 await value("document.querySelector('#capture-mode').click()");await until("cameraControl.data.live.owned&&document.querySelector('#live-image').naturalWidth===48&&!document.querySelector('#live-image').hidden");
 assert.equal(await value("document.querySelector('#stage').classList.contains('capture-preview-mode')"),false,'Photo preview covered live stream');
 assert.equal(await value("document.querySelector('#live-zoom').hidden"),false);
 for(const zoom of [5,10,1]){
  await value("document.querySelector('[data-live-zoom=\""+zoom+"\"]').click()");
  await until('!cameraControl.busy&&cameraControl.data.live.zoom==='+zoom);
  assert.equal(await value("document.querySelector('[data-live-zoom=\""+zoom+"\"]').getAttribute('aria-pressed')"),'true');
 }
 assert.equal(await value("document.querySelector('#shutter').disabled"),true);
 assert.equal(await value("document.querySelector('#capture-mode').getAttribute('aria-pressed')"),'true');
 await value("document.querySelector('#capture-mode').click()");await until("!cameraControl.busy&&!cameraControl.data.live.owned&&planetariumState.active");
 await value("document.querySelector('#capture-mode').click()");await until("cameraControl.data.live.owned&&!document.querySelector('#live-image').hidden");
 await value("document.querySelector('#atlas-button').click()");await until('!cameraControl.busy&&!cameraControl.data.live.owned&&planetariumState.active');
 await value("document.querySelector('#capture-mode').click()");await until('cameraControl.data.live.owned');
 await value("Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))");
 await wait(250);
 assert(cam.live.active&&cam.live.owned);
 await value("delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))");
 await until("cameraControl.data.live.owned&&!document.querySelector('#live-image').hidden");
 await value("document.querySelector('#live-stop').click()");
 await until('!cameraControl.busy&&!cameraControl.data.live.owned');
 cam.live.active=true;cam.live.owned=false;await value('cameraControl.refresh()');await until('cameraControl.data.live.active&&!cameraControl.data.live.owned&&!cameraControl.busy');assert.equal(await value("document.querySelector('#capture-mode').disabled"),true,'External stream exposed start');
 cam.live.active=false;cam.live.supported=false;await value('cameraControl.refresh()');await until('cameraControl.data.live.supported===false&&!cameraControl.busy');assert.equal(await value("document.querySelector('#capture-mode').disabled"),true);
 assert.equal(calls.filter(c=>c.method==='POST'&&c.path.endsWith('/live-start')).length,3);
 assert.equal(calls.filter(c=>c.method==='POST'&&c.path.endsWith('/live-stop')).length,3);
 assert.equal(errors.length,0,errors.join('\n'));
 console.log('PASS: Live View rail button, explicit arm, exposure exclusion, photo-to-live, JPEG display, shutter lock, stop/restart, planetarium exit, background pause/resume, external/unsupported stream; all commands intercepted');
}finally{closing=true;if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

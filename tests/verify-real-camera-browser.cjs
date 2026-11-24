/* Integração da câmera no navegador com requisições interceptadas; sem hardware. */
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



 // Intercept EVERY camera request before entering real mode. No physical POST can escape.
 let fixture={schemaVersion:1,source:'ekos-camera',simulated:false,csrf:'fixture-token',ready:true,armed:false,cameras:['Dedicated CCD'],camera:'Dedicated CCD',error:null,run:null,pendingCommand:null,live:{supported:true,active:false,owned:false,sequence:0,error:null},capabilities:{liveView:true,exposure:{min:.0001,max:3600},frameTypes:['LIGHT','DARK','FLAT','BIAS'],iso:[],formats:[],encodings:[{id:'FITS',label:'FITS'},{id:'Native',label:'Native'}]}};
 const fixtureJPEG="/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAgADADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCnRRRXzJ8EFFFFABRRRQAUUUUAFFFFABRRRQB//9k=";let liveSequence=0;
 const waitCamera=async()=>{for(let i=0;i<150;i++){if(await value('!cameraControl.busy&&!cameraControl.loading'))return;await wait(100);}throw Error('Camera fixture did not settle');};
 const writes=[];
 await send('Fetch.enable',{patterns:[{urlPattern:'*/pwa/bridge/camera*',requestStage:'Request'}]});
 const original=ws.onmessage;
 ws.onmessage=async e=>{
  const m=JSON.parse(e.data);if(m.method!=='Fetch.requestPaused')return original(e);
  const {requestId,request}=m.params;let result=fixture;
  if(new URL(request.url).pathname.endsWith('/live/frame')){
   await send('Fetch.fulfillRequest',{requestId,responseCode:fixture.live.active?200:204,responseHeaders:[{name:'Content-Type',value:'image/jpeg'},{name:'X-Frame-Sequence',value:String(++liveSequence)},{name:'X-Frame-Time',value:String(Date.now())}],body:fixture.live.active?fixtureJPEG:''});return;
  }
  if(request.method==='POST'){
   const action=new URL(request.url).pathname.split('/').pop(),body=JSON.parse(request.postData);writes.push({action,body});
   assert.equal(request.headers['X-Astroberry-CSRF']||request.headers['x-astroberry-csrf'],'fixture-token');
   if(action==='live-start'){fixture.live.active=true;fixture.live.owned=true;}if(action==='live-stop'){fixture.live.active=false;fixture.live.owned=false;}
   if(action==='arm')fixture.armed=true;if(action==='release')fixture.armed=false;
   if(action==='start')fixture.run={id:'fixture-run',state:'Running',completed:0,total:body.settings.quantity,exposure:body.settings.exposure,remaining:body.settings.exposure,frameType:body.settings.frameType,prefix:'dark-m42-24112026',directory:'24112026/m42/dark/fixture-run',date:'24112026'};
   if(action==='pause')fixture.run.state='Paused';if(action==='resume')fixture.run.state='Running';if(action==='abort')fixture.run.state='Aborted';result={ok:true};
  }
  await send('Fetch.fulfillRequest',{requestId,responseCode:200,responseHeaders:[{name:'Content-Type',value:'application/json'}],body:Buffer.from(JSON.stringify(result)).toString('base64')});
 };
 assert.equal(await value('cameraControl.real'),false);
 await value("document.querySelector('#frame-kind').click();openCapturePanel();document.querySelector('#camera-integration-button').click()");
 for(let i=0;i<100;i++){if(await value('cameraControl.data?.ready===true'))break;await wait(100);}
 assert.equal(await value('cameraControl.real'),true);assert.equal(writes.length,0);
 assert.equal(await value("document.querySelector('#real-camera-iso-label').hidden"),true);
 assert.equal(await value("document.querySelector('#iso-button').hidden"),true);
 assert.equal(await value("document.querySelector('#shutter').disabled"),true);
 await value("document.querySelector('#real-camera-arm').click()");await waitCamera();
 assert.equal(await value('cameraControl.data.armed'),true);
 await value("cameraControl.settings.exposure=2;cameraControl.settings.quantity=3;cameraControl.settings.target='M42';cameraControl.settings.frameType='DARK';cameraControl.render()");
 assert.equal(writes.length,1,'Settings unexpectedly sent a command');
 await value("document.querySelector('#shutter').click()");await waitCamera();
 assert.equal(writes[1].action,'start');assert.equal(writes[1].body.settings.frameType,'DARK');
 assert.equal(await value("document.querySelector('#fov-frame').hidden"),false);
 fixture.run.remaining=1;fixture.run.completed=1;await value('(async()=>{while(cameraControl.loading)await new Promise(r=>setTimeout(r,50));await cameraControl.refresh()})()');
 assert.equal(await value("document.querySelector('#shutter').style.getPropertyValue('--exposure-percent')"),'50.00');
 assert.equal(await value("document.querySelector('#sequence-badge').textContent"),'EKOS '+String.fromCharCode(183)+' 1/3');
 await value("document.querySelector('#shutter').click()");await waitCamera();assert.equal(fixture.run.state,'Paused');
 await value("document.querySelector('#shutter').click()");await waitCamera();assert.equal(fixture.run.state,'Running');
 await value('(async()=>{await cameraControl.command("abort");cameraControl.open()})()');
 assert.equal(fixture.run.state,'Aborted');
 await value("document.querySelector('#real-camera-live').click()");
 for(let i=0;i<100;i++){if(await value("document.querySelector('#live-image').naturalWidth===48&&!document.querySelector('#live-image').hidden"))break;await wait(100);}
 assert.equal(await value("document.querySelector('#live-image').naturalWidth"),48,'Native stream fixture not displayed');
 assert.equal(await value("document.querySelector('#stage').classList.contains('live-mode')"),true);
 assert.equal(await value("document.querySelector('#shutter').disabled"),true,'Exposure allowed during live stream');
 assert.equal(writes.at(-1).action,'live-start');
 await value("document.querySelector('#live-sky').click()");await waitCamera();
 assert.equal(fixture.live.active,false);assert.equal(await value('planetariumState.active'),true);
 assert.equal(writes.at(-1).action,'live-stop');

 await send('Page.captureScreenshot',{format:'png'}).then(r=>fs.writeFileSync(path.join(os.tmpdir(),'camera-real-qa.png'),Buffer.from(r.data,'base64')));
 await value('cameraControl.exit()');assert.equal(await value('cameraControl.real'),false);
 assert.equal(await value('bridge.simulated'),true);assert.equal(await value('sequence.active'),false);
 assert.equal(await value("document.querySelector('#iso-button').hidden"),false);
 assert(!requests.some(u=>/^https?:/.test(u)&&new URL(u).origin!==previewOrigin));assert.equal(errors.length,0,errors.join('\n'));
 console.log('PASS: fully intercepted camera and Live View commands, actual JPEG fixture displayed, native exposure blocked during stream, dedicated camera without fictional ISO, driver formats, frame settings without commands, arm/start/pause/resume/abort, observed 50% ring and1/3 counter, simulation restored');
}finally{if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

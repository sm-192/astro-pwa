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


 const jpeg="/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAgADADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCnRRRXzJ8EFFFFABRRRQAUUUUAFFFFABRRRQB//9k=";

 const mount={schemaVersion:1,source:'ekos-mount',simulated:false,ready:true,armed:false,csrf:'fixture-token',state:'idle',error:null,mount:{device:'OnStep fixture',raHoursEOD:5.5,decDegreesEOD:-5,azimuth:180,altitude:60,slewStatus:1,parked:false,tracking:true,limits:[20,85],limitsEnabled:true}};
 const cam={schemaVersion:1,source:'ekos-camera',simulated:false,ready:true,armed:false,csrf:'fixture-token',camera:'Camera fixture',cameras:['Camera fixture'],run:null,error:null,queueState:'Idle',capabilities:{liveView:false,exposure:{min:.001,max:3600},frameTypes:['LIGHT'],iso:[],formats:[],encodings:[{id:'FITS',label:'FITS'}],controls:{}},live:{active:false,owned:false,supported:false}};
 const solve={raDegrees:83.8,decDegrees:-5.4,utc:'2026-11-25T03:00:00',fieldWidthDegrees:4,fieldHeightDegrees:3,scaleXArcsec:2,scaleYArcsec:2,fitsYPositionAngleDegrees:15};
 const alignment={schemaVersion:1,source:'plate-alignment',simulated:false,mountCommandsEnabled:true,captureSupported:true,state:'idle',result:null,error:null,job:null,solverAvailable:true,indexesReady:true,csrf:'fixture-token',iterations:[]};
 const result={totalErrorArcmin:2,altErrorArcmin:1,azErrorArcmin:1,axisAzDegrees:180,axisAltDegrees:30};
 const polar={schemaVersion:1,source:'polar-three-solves',automaticMountCommands:false,nativeEkosPAH:false,observer:{latitude:-30,longitude:40,height:0,pressure:0},state:'complete',points:[0,1,2].map(i=>({raDegrees:80+i,decDegrees:-30,utc:'2026-11-25T03:00:0'+i})),result,error:null,csrf:'fixture-token',indexesReady:true,solverAvailable:true,captureSupported:true,refreshCount:0,refresh:null};
 let mountOffline=false;
 const calls=[];await send('Fetch.enable',{patterns:[{urlPattern:'*/pwa/bridge/*',requestStage:'Request'}]});
 const previous=ws.onmessage;ws.onmessage=async e=>{
  const m=JSON.parse(e.data);if(m.method!=='Fetch.requestPaused')return previous(e);
  const {requestId,request}=m.params,url=new URL(request.url);calls.push({path:url.pathname,method:request.method});let value={},type='application/json',body,status=200;
  if(request.method==='GET'){
   if(url.pathname.endsWith('/mount')){value=mountOffline?{error:'mount-read-unavailable'}:mount;if(mountOffline)status=503;}
   else if(url.pathname.endsWith('/camera'))value=cam;
   else if(url.pathname.endsWith('/alignment'))value=alignment;
   else if(url.pathname.endsWith('/polar'))value=polar;
   else if(url.pathname.endsWith('/files/image-info'))value={name:'refresh.fits',format:'FITS',width:96,height:64,histogram:Array(64).fill(10)};
   else if(url.pathname.endsWith('/files/preview')){type='image/jpeg';body=jpeg;}
  }else{
   assert.equal(request.headers['X-Astroberry-CSRF']||request.headers['x-astroberry-csrf'],'fixture-token');
   const input=JSON.parse(request.postData);
   if(url.pathname.endsWith('/mount/arm'))mount.armed=true;
   else if(url.pathname.endsWith('/camera/arm'))cam.armed=true;
   else if(url.pathname.endsWith('/mount/limits')){assert.equal(input.minimum,20);assert.equal(input.maximum,85);}
   else if(url.pathname.endsWith('/mount/goto')){assert.equal(input.observer.latitude,-30);assert.equal(input.target.frame,'J2000');mount.state='complete';}
   else if(url.pathname.endsWith('/alignment/goto')){
    assert.equal(input.attempts,3);assert.equal(input.observer.latitude,-30);assert.equal(input.settings.camera,'Camera fixture');
    alignment.state='complete';alignment.iterations=[{attempt:1,separationArcsec:80},{attempt:2,separationArcsec:2}];
    alignment.result={path:'refresh.fits',solution:solve,comparison:{target:input.target,separationArcsec:2,toleranceArcsec:30,withinTolerance:true,eastArcsec:1,northArcsec:1}};
   }else if(url.pathname.endsWith('/polar/capture-refresh')){
    assert.equal(input.settings.camera,'Camera fixture');assert.equal(input.settings.frameType,'LIGHT');assert.equal(input.tracking,'sidereal');
    polar.error=null;polar.refreshCount++;polar.refresh={path:'refresh.fits',width:96,height:64,centerPixel:[47.5,31.5],targetPixel:[50,28],tracking:'sidereal',utc:solve.utc,result:{...result,totalErrorArcmin:1}};
    polar.result=polar.refresh.result;
   }else if(url.pathname.endsWith('/polar/cancel'))polar.error='cancelled';
   else throw Error('Unexpected command '+url.pathname);
   value={ok:true};
  }
  try{await send('Fetch.fulfillRequest',{requestId,responseCode:status,responseHeaders:[{name:'Content-Type',value:type}],body:body||Buffer.from(JSON.stringify(value)).toString('base64')});}catch(error){if(!closing)throw error;}
 };
 const until=async expression=>{for(let i=0;i<150;i++){if(await value(expression))return;await wait(100);}throw Error(expression);};
 await value('mountControlUI.open()');await until("!document.querySelector('#real-mount-arm').disabled");
 assert.equal(calls.filter(c=>c.method==='POST').length,0,'Opening controls sent hardware command');
 await value("document.querySelector('#real-mount-arm').click()");await until('mountControlUI.armed');
 assert(await value("document.querySelector('.simulation').textContent.includes('MONTAGEM EKOS')"));
 await value("selectSessionTarget(atlasCatalog.resolve('M42').id);document.querySelector('#real-mount-lat').value='-30';document.querySelector('#real-mount-lon').value='40';document.querySelector('#real-mount-limits').click()");
 await until("!document.querySelector('#real-mount-goto').disabled");
 await value("document.querySelector('#real-mount-goto').click()");await until("document.querySelector('#real-mount-status').textContent.includes('dispon')");
 assert(calls.some(c=>c.path.endsWith('/mount/goto')));
 await value('cameraControl.enter()');await until("!document.querySelector('#real-camera-arm').disabled");
 await value("document.querySelector('#real-camera-arm').click()");await until('cameraControl.data.armed&&!cameraControl.busy');
 await value('plateAlignmentUI.open()');await until("!document.querySelector('#alignment-goto').disabled");
 await value("document.querySelector('#alignment-goto').click()");await until("!document.querySelector('#alignment-result').hidden");
 assert(await value("document.querySelector('#alignment-status').textContent.includes('2 medida')"));
 await value('polarAlignmentUI.open()');await until("!!document.querySelector('#polar-refresh-capture')&&!document.querySelector('#polar-refresh-capture').disabled");
 await value("document.querySelector('#polar-refresh-capture').click()");await until('polarAlignmentUI.snapshot.refreshCount===1&&!polarAlignmentUI.busy');
 await value("document.querySelector('#polar-refresh-view').click()");await until("document.querySelector('#capture-preview-image').naturalWidth===48&&!document.querySelector('#polar-correction-overlay').hidden");
 assert(await value("Number.isFinite(Number(document.querySelector('#polar-correction-target').getAttribute('cx')))"));
 await value('polarAlignmentUI.open()');await until("!!document.querySelector('#polar-refresh-loop')&&!document.querySelector('#polar-refresh-loop').disabled");
 await value("document.querySelector('#polar-refresh-loop').click()");await until('polarAlignmentUI.snapshot.refreshCount>=2&&!polarAlignmentUI.busy');
 await value("document.querySelector('#polar-correction-stop').click()");await until('!polarCorrectionUI.continuous&&!polarAlignmentUI.busy');
 const count=polar.refreshCount;await wait(2300);assert.equal(polar.refreshCount,count,'Photos continued after stop');
 await value('polarAlignmentUI.open()');await until("!!document.querySelector('#polar-refresh-loop')&&!document.querySelector('#polar-refresh-loop').disabled");
 await value("document.querySelector('#polar-refresh-loop').click()");await until(`polarAlignmentUI.snapshot.refreshCount>${count}&&!polarAlignmentUI.busy`);
 await value('showPlanetarium()');assert.equal(await value('polarCorrectionUI.continuous'),false);
 const afterNavigation=polar.refreshCount;await wait(2300);assert.equal(polar.refreshCount,afterNavigation,'Photos continued after returning to sky');
 mountOffline=true;await value('mountControlUI.open()');await until('!mountControlUI.armed');
 assert.equal(await value("document.querySelector('#mount-ra').value"),'\u2014');
 assert.equal(errors.length,0,errors.join('\n'));
 assert(!requests.some(u=>/^https?:/.test(u)&&new URL(u).origin!==previewOrigin));
 console.log('PASS: native mount enable/limits/goto, camera enable, corrected GoTo request, polar refresh overlay, repeated photos stop, all commands intercepted, no hardware/external assets');
}finally{closing=true;if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

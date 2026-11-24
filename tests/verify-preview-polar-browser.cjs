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

 let polar={schemaVersion:1,source:'polar-three-solves',automaticMountCommands:false,nativeEkosPAH:false,observer:null,state:'idle',points:[],result:null,error:null,csrf:'fixture-token',indexesReady:true,solverAvailable:true};
 const cam={schemaVersion:1,source:'ekos-camera',simulated:false,csrf:'fixture-token',ready:true,armed:false,cameras:['Dedicated'],camera:'Dedicated',run:null,error:null,capabilities:{liveView:false,exposure:{min:.001,max:3600},frameTypes:['LIGHT'],iso:[],formats:[],encodings:[{id:'FITS',label:'FITS'}],controls:{gain:{min:0,max:500,step:1,value:100},offset:{min:0,max:100,step:1,value:10}}},live:{supported:false,active:false,owned:false}};
 const calls=[];await send('Fetch.enable',{patterns:[{urlPattern:'*/pwa/bridge/*',requestStage:'Request'}]});
 const previous=ws.onmessage;ws.onmessage=async e=>{
  const m=JSON.parse(e.data);if(m.method!=='Fetch.requestPaused')return previous(e);
  const {requestId,request}=m.params,url=new URL(request.url);calls.push({url:url.pathname,method:request.method,stretch:url.searchParams.get('stretch')});
  let result={},type='application/json',body;
  if(url.pathname.endsWith('/files/image-info'))result={path:'test0.fits',name:'test0.fits',format:'FITS',frameType:'Light',width:96,height:64,bayer:true,histogram:Array(64).fill(10)};
  else if(url.pathname.endsWith('/files/preview')){type='image/jpeg';body=jpeg;}
  else if(url.pathname.endsWith('/camera'))result=cam;
  else if(url.pathname.endsWith('/polar'))result=polar;
  else if(request.method==='POST'&&url.pathname.includes('/polar/')){
   const action=url.pathname.split('/').pop(),input=JSON.parse(request.postData);
   assert.equal(request.headers['X-Astroberry-CSRF']||request.headers['x-astroberry-csrf'],'fixture-token');
   if(action==='reset'){polar.observer=input.observer;polar.points=[];polar.state='ready';}
   if(action==='measure'){
    const n=polar.points.length;polar.points.push({path:input.path,raDegrees:180+n,decDegrees:-20,utc:'2026-11-24T20:0'+n+':00'});
    if(polar.points.length===3){polar.state='complete';polar.result={totalErrorArcmin:2.3,altErrorArcmin:1,azErrorArcmin:2,axisAzDegrees:.03,axisAltDegrees:30.1};}
   }
   result={ok:true};
  }else if(request.method==='POST')throw Error('Unexpected hardware command '+url.pathname);
  try{await send('Fetch.fulfillRequest',{requestId,responseCode:200,responseHeaders:[{name:'Content-Type',value:type}],body:body||Buffer.from(JSON.stringify(result)).toString('base64')});}catch(error){if(!closing)throw error;}
 };
 const until=async expression=>{for(let i=0;i<150;i++){if(await value(expression))return;await wait(100);}throw Error(expression);};
 await value('imagePreviewUI.show("test0.fits")');await until("document.querySelector('#capture-preview-image').naturalWidth===48");
 assert.equal(await value("document.querySelector('#stage').classList.contains('capture-preview-mode')"),true);
 assert.equal(await value("document.querySelector('#demo-label').hidden"),true);
 assert.equal(await value("document.querySelector('#capture-preview-name').textContent.includes('test0.fits')"),true);
 await value("document.querySelector('#capture-preview-stretch').click()");
 await until("document.querySelector('#capture-preview-stretch').getAttribute('aria-pressed')==='false'");
 await value("document.querySelector('#capture-preview-sky').click()");
 assert.equal(await value('planetariumState.active'),true);
 assert.equal(await value("document.querySelector('#capture-preview-image').hidden"),true);
 await value('cameraControl.enter()');await until("!document.querySelector('#real-camera-gain-label').hidden");
 assert.equal(await value("document.querySelector('#real-camera-gain').max"),'500');
 await value("document.querySelector('#real-camera-gain').value='200';document.querySelector('#real-camera-gain').dispatchEvent(new Event('input',{bubbles:true}))");
 assert.equal(await value('cameraControl.settings.gain'),200);
 await value('polarAlignmentUI.useImage("test0.fits")');await until("!document.querySelector('#polar-lat').disabled");
 await value("document.querySelector('#polar-lat').value='30';document.querySelector('#polar-lon').value='40';document.querySelector('#polar-setup').requestSubmit()");
 await until("!document.querySelector('#polar-measure').disabled");
 for(let n=0;n<3;n++){
  if(n)await value(`polarAlignmentUI.useImage('test${n}.fits')`);
  await until("!document.querySelector('#polar-measure').disabled");
  await value("document.querySelector('#polar-measure').click()");
  await until(`document.querySelector('#polar-points').children.length===${n+1}`);
 }
 assert.equal(await value("document.querySelector('#polar-result').hidden"),false);
 assert.equal(await value("document.querySelector('#polar-capture').disabled"),true,'Unarmed camera could capture');
 assert(!calls.some(c=>c.method==='POST'&&c.url.includes('/camera/')),'Hardware write escaped fixture');
 assert.equal(errors.length,0,errors.join('\n'));
 console.log('PASS: real-file preview fixture, stretch, histogram, return to sky, driver gain controls, manual polar setup/three measures/result, no camera/mount command');
}finally{closing=true;if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

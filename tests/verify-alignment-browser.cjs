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



 let snapshot={schemaVersion:1,source:'plate-alignment',simulated:false,mountCommandsEnabled:false,state:'idle',result:null,error:null,job:null,solverAvailable:true,indexesReady:true,csrf:'fixture-token'};
 snapshot.captureSupported=true;
 const calls=[];let solves=0,lastResult=null,captureSettings=null;
 const cameraFixture={schemaVersion:1,source:'ekos-camera',simulated:false,ready:true,armed:true,csrf:'fixture-token',camera:'Test camera',cameras:['Test camera'],run:null,error:null,capabilities:{exposure:{min:.001,max:3600},iso:[],formats:[],frameTypes:['LIGHT','DARK'],encodings:[{id:'FITS',label:'FITS'}],liveView:false},live:{owned:false,active:false}};
 await send('Fetch.enable',{patterns:[{urlPattern:'*/pwa/bridge/*',requestStage:'Request'}]});
 const previous=ws.onmessage;ws.onmessage=async e=>{
  const m=JSON.parse(e.data);if(m.method!=='Fetch.requestPaused')return previous(e);
  const {requestId,request}=m.params,url=new URL(request.url);calls.push({path:url.pathname,method:request.method});let result={};
  if(url.pathname.endsWith('/alignment'))result=snapshot;
  else if(url.pathname.endsWith('/camera'))result=cameraFixture;
  else if(request.method==='POST'){
   assert(url.pathname.startsWith('/pwa/bridge/alignment/'),'Hardware command attempted');
   assert.equal(request.headers['X-Astroberry-CSRF']||request.headers['x-astroberry-csrf'],'fixture-token');
   const input=JSON.parse(request.postData),action=url.pathname.split('/').pop();
   if(action==='solve'){
    assert.equal(input.path,'test.fits');assert.equal(input.target.frame,'J2000');assert.equal(input.toleranceArcsec,30);
    solves++;snapshot.job='fixture-'+solves;snapshot.error=null;
    snapshot.state=solves===1?'complete':'solving';
    snapshot.result=solves===1?{path:input.path,solution:{raDegrees:83.8,decDegrees:-5.4,utc:'2026-11-24T22:00:00',fieldWidthDegrees:4,fieldHeightDegrees:3,scaleXArcsec:2,scaleYArcsec:2,fitsYPositionAngleDegrees:15},comparison:{target:input.target,separationArcsec:12,toleranceArcsec:30,withinTolerance:true,eastArcsec:10,northArcsec:6}}:null;
    if(snapshot.result)lastResult=snapshot.result;
   }else if(action==='capture'){
    captureSettings=input.settings;assert.equal(input.settings.camera,'Test camera');
    snapshot.state='complete';snapshot.error=null;snapshot.result=lastResult;
   }else if(action==='cancel'){snapshot.state='error';snapshot.error='cancelled';snapshot.result=null;}else throw Error(action);
   result={ok:true};
  }
  try{await send('Fetch.fulfillRequest',{requestId,responseCode:200,responseHeaders:[{name:'Content-Type',value:'application/json'}],body:Buffer.from(JSON.stringify(result)).toString('base64')});}catch(error){if(!closing)throw error;}
 };
 const until=async expression=>{for(let i=0;i<150;i++){if(await value(expression))return;await wait(100);}throw Error(expression);};
 assert.equal(await value("document.querySelector('#solve-button').disabled"),false);
 await value("selectSessionTarget(atlasCatalog.resolve('M42').id);document.querySelector('#solve-button').click()");
 await until("document.querySelector('#alignment-status').textContent.includes('FITS')");
 assert.equal(await value("document.querySelector('#alignment-solve').disabled"),true);
 await value("plateAlignmentUI.useImage('test.fits')");await until("!document.querySelector('#alignment-solve').disabled");
 await value("document.querySelector('#alignment-solve').click()");await until("!document.querySelector('#alignment-result').hidden");
 assert(await value("document.querySelector('#alignment-offset').textContent.includes('12.0')"));
 assert(await value("document.querySelector('#alignment-offset').textContent.includes('NESTE ARQUIVO')"));
 assert.equal(await value("document.querySelector('#alignment-plot').getBoundingClientRect().width"),180);
 assert.equal(await value('planetariumState.active'),true);
 await value("document.querySelector('#alignment-center').click()");assert.equal(await value('planetariumState.active'),true);
 assert.equal(await value('planetariumState.preview.frame'),'ICRS');
 await value("plateAlignmentUI.useImage('test.fits')");await until("!document.querySelector('#alignment-solve').disabled");
 await value("document.querySelector('#alignment-solve').click()");await until("!document.querySelector('#alignment-cancel').disabled");
 await value("document.querySelector('#alignment-cancel').click()");await until("document.querySelector('#alignment-status').textContent.includes('cancelada')");
 assert.equal(await value("document.querySelector('#alignment-capture').disabled"),true,'Unarmed/unselected real mode could capture');
 await value('cameraControl.real=true');
 await value('cameraControl.data='+JSON.stringify(cameraFixture));
 const before=await value('cameraControl.settings.quantity=7;cameraControl.settings.frameType="DARK";cameraControl.render();JSON.stringify(cameraControl.settings)');
 await until("!document.querySelector('#alignment-capture').disabled");
 await value("document.querySelector('#alignment-capture').click()");await until("!document.querySelector('#alignment-result').hidden");
 assert.equal(await value('JSON.stringify(cameraControl.settings)'),before,'Capture-and-solve changed session settings');
 assert(captureSettings,'Capture workflow was not requested');
 assert(calls.filter(c=>c.method==='POST').every(c=>c.path.includes('/alignment/')));
 assert.equal(errors.length,0,errors.join('\n'));
 assert(!requests.some(u=>/^https?:/.test(u)&&new URL(u).origin!==previewOrigin));
 console.log('PASS: Plate Solve/FITS/error diagram, real capture workflow request fully intercepted, armed-mode gate, session settings preserved, cancellation, no hardware or external requests');
}finally{closing=true;if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

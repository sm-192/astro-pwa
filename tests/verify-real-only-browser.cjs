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

 const calls=[];
 const session={schemaVersion:1,source:'ekos-session',realOnly:true,csrf:'fixture-token',profiles:[
 {name:'Real profile',drivers:[{role:'CCD',label:'Real camera'}],eligible:true},
 {name:'Disguised',drivers:[{role:'CCD',label:'CCD Simulator'}],eligible:false,reason:'simulator-not-allowed'}],
 ekosStatus:0,indiStatus:0,state:'idle',serverConflict:true,owned:false,error:null};
 await send('Fetch.enable',{patterns:[{urlPattern:'*/pwa/bridge/*',requestStage:'Request'}]});
 const previous=ws.onmessage;ws.onmessage=async e=>{
  const m=JSON.parse(e.data);if(m.method!=='Fetch.requestPaused')return previous(e);
  const {requestId,request}=m.params,url=new URL(request.url);calls.push({path:url.pathname,method:request.method});
  let data={},status=200;
  if(request.method!=='GET'){status=403;data={error:'test-command-forbidden'};}
  else if(url.pathname.endsWith('/session'))data=session;
  else if(url.pathname.endsWith('/camera'))data={schemaVersion:1,source:'ekos-camera',simulated:false,ready:false,armed:false,cameras:[],csrf:'fixture-token',run:null,error:'ekos-not-ready',live:{owned:false}};
  else if(url.pathname.endsWith('/mount'))data={schemaVersion:1,source:'ekos-mount',simulated:false,ready:false,armed:false,csrf:'fixture-token',state:'idle',error:'ekos-not-ready'};
  try{await send('Fetch.fulfillRequest',{requestId,responseCode:status,responseHeaders:[{name:'Content-Type',value:'application/json'}],body:Buffer.from(JSON.stringify(data)).toString('base64')});}catch(error){if(!closing)throw error;}
 };
 await send('Page.navigate',{url:previewUrl});
 const until=async expression=>{for(let i=0;i<120;i++){if(await value(expression))return;await wait(100);}throw Error('Timeout '+expression);};
 await until("typeof cameraControl!=='undefined'&&cameraControl.data&&!cameraControl.loading&&typeof ekosSessionUI!=='undefined'");
 assert.equal(await value('bridge.simulated'),false);
 assert.equal(await value('cameraControl.real'),true);
 assert.equal(await value("document.querySelector('#shutter').disabled"),true);
 assert.equal(await value("document.querySelector('#battery-percent').textContent"),'\u2014%');
 assert.equal(await value("document.querySelector('#rotation-confirm').disabled"),true);
 assert.equal(await value("document.querySelector('#reported-readout').textContent"),'\u2014');
 assert(!requests.some(u=>/\/(capture-sequence|battery)\.js(?:\?|$)/.test(u)));
 await value("document.querySelector('#focus-button').click()");
 assert(await value("document.querySelector('#utility-body').textContent.includes('Nenhum comando')"));
 await value("document.querySelector('#connection-button').click()");await until("document.querySelector('#session-profile')?.options.length===2");
 assert.equal(await value("document.querySelector('#session-profile').value"),'Real profile');
 assert.equal(await value("document.querySelector('#session-profile').options[1].disabled"),true);
 assert.equal(await value("document.querySelector('#session-start').disabled"),true);
 assert.equal(await value("document.querySelector('#session-conflict').hidden"),false);
 assert.equal(await value("document.querySelector('#session-manager').href"),previewOrigin.replace(/:\d+$/,'')+':8624/');
 await value('cameraControl.open()');
 assert(await value("document.querySelector('#real-camera-sim').textContent.includes('Desabilitar')"));
 await wait(3300);
 assert.equal(calls.filter(c=>c.method!=='GET').length,0,'Startup or browsing sent an automatic command');
 assert.equal(errors.length,0,errors.join('\n'));
 console.log('PASS: native-only startup, zero automatic POST, unavailable controls, unknown battery/rotator, blocked simulator profiles, existing INDI conflict; no hardware');
}finally{closing=true;if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

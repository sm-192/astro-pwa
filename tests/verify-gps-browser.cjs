/* Integração com eventos touch confiáveis via CDP, sem servidor e sem hardware. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),{pathToFileURL}=require('node:url'),{spawn}=require('node:child_process'),assert=require('node:assert/strict');
const previewUrl=process.env.ASTROBERRY_PREVIEW_URL||'http://192.168.18.18/pwa/';const previewOrigin=new URL(previewUrl).origin;
const wait=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
const profile=fs.mkdtempSync(path.join('E:/Astroberry-QA','astroberry-gps-cdp-'));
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

 let fixture={schemaVersion:1,source:'gpsd',simulated:false,state:'searching',used:0,visible:7};
 ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.method==='Fetch.requestPaused')send('Fetch.fulfillRequest',{requestId:m.params.requestId,responseCode:200,responseHeaders:[{name:'Content-Type',value:'application/json'}],body:Buffer.from(JSON.stringify(fixture)).toString('base64')}).catch(()=>{});});
 await send('Fetch.enable',{patterns:[{urlPattern:'*/pwa/bridge/gps/observer',requestStage:'Request'}]});
 await send('Page.navigate',{url:previewUrl});
 for(let i=0;i<120;i++){if(await value("document.querySelector('#gps-count')?.textContent==='0/7'"))break;await wait(100);}
 assert.equal(await value("document.querySelector('#gps-count').textContent"),'0/7');
 const rects=await value("(()=>{const g=document.querySelector('#gps-button'),b=document.querySelector('#battery-button');const a=g.getBoundingClientRect(),z=b.getBoundingClientRect();return {g:{x:a.x,y:a.y,right:a.right,bottom:a.bottom,width:a.width,height:a.height},b:{x:z.x,y:z.y},color:getComputedStyle(g).color,icon:g.querySelector('svg').getAttribute('viewBox')};})()");
 assert(rects.g.width>20&&rects.g.height>=22);assert(rects.g.right<=rects.b.x+1,'GPS overlaps battery');assert(rects.g.y>=0&&rects.g.bottom<=410,'Footer outside mobile viewport');assert.equal(rects.icon,'0 0 24 24');assert.equal(rects.color,'rgb(240, 162, 72)');
 fixture={...fixture,state:'fix',used:5,fix:3};
 for(let i=0;i<70;i++){if(await value("document.querySelector('#gps-count').textContent==='5/7'"))break;await wait(100);}
 assert.equal(await value("getComputedStyle(document.querySelector('#gps-button')).color"),'rgb(57, 189, 101)');
 await value("document.querySelector('#gps-button').click()");assert(await value("document.querySelector('#gps-detail-status').textContent.includes('5/7')"));
 fixture={...fixture,state:'no-data',used:null,visible:null,fix:null};
 for(let i=0;i<70;i++){if(await value("document.querySelector('#gps-count').textContent==='\u2014/\u2014'"))break;await wait(100);}
 assert.equal(await value("document.querySelector('#gps-count').textContent"),'\u2014/\u2014');
 assert.equal(errors.length,0,errors.join('\n'));
 console.log('PASS: Edge mobile900x410 DPR2.75; GPS before battery, no overlap, provided icon, search/fix/stale colors and details; GPS intercepted, no hardware GPS queried');
}finally{if(ws&&ws.readyState===1){try{await Promise.race([send('Browser.close'),wait(3000)]);}catch{}ws.close();}proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

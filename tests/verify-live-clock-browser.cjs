'use strict';
// Modified local frontend + static Pi assets. Every bridge request is mocked;
// no POST or equipment query is allowed to reach the Pi.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),{spawn}=require('node:child_process'),assert=require('node:assert/strict');
const base=process.env.ASTROBERRY_PREVIEW_URL||'http://192.168.18.18/pwa/';
const wait=ms=>new Promise(r=>setTimeout(r,ms)),root=path.resolve(__dirname,'../frontend');
(async()=>{
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),'astro-direct-ui-'));
 const browser=spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',['--headless','--disable-gpu','--no-first-run','--disable-background-networking','--remote-debugging-port=0','--window-size=1000,500','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'});
 let ws,send,closing=false;const errors=[],posts=[];
 try{
  let port;for(let i=0;i<100;i++){try{port=fs.readFileSync(path.join(profile,'DevToolsActivePort'),'utf8').split('\n')[0];break;}catch{}await wait(100);}
  assert(port,'Edge did not start');const pages=await(await fetch('http://127.0.0.1:'+port+'/json/list')).json();
  ws=new WebSocket(pages.find(p=>p.type==='page').webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j;});
  let sequence=0;const pending=new Map();
  send=(method,params={})=>new Promise((r,j)=>{const id=++sequence;const timer=setTimeout(()=>{pending.delete(id);j(Error('CDP timeout: '+method));},15000);pending.set(id,[v=>{clearTimeout(timer);r(v);},e=>{clearTimeout(timer);j(e);}]);ws.send(JSON.stringify({id,method,params}));});
  ws.onclose=()=>{for(const [,j]of pending.values())j(Error('CDP connection closed'));pending.clear();};
  const link={schemaVersion:1,source:'onstep-link',csrf:'fixture',state:'idle',error:null,controlEpoch:1,benchArmed:false,rotatorEnabled:false,
   bluetooth:{available:true,devices:[]},native:{connected:true,driverReady:true,moving:false,tracking:false,parked:false,controllerError:'None',rates:['0','1'],rateLabels:['1x','Max'],
    diagnostics:{controllerFault:null,rotatorReason:null},rotator:{supported:true,zeroSupported:true,angle:10,minimum:-90,maximum:90,state:'Ok'}}};
  const mount={schemaVersion:1,source:'ekos-mount',simulated:false,csrf:'fixture',ready:true,armed:true,state:'idle',error:null,
   mount:{device:'Fixture',parked:false,slewStatus:0,raHoursEOD:5,decDegreesEOD:0,altitude:45,azimuth:180,limits:[20,85],limitsEnabled:true,hourAngle:0}};
  const focus={csrf:'fixture',state:'idle',active:false,error:null,samples:[],result:null,settings:null,hardware:{position:500,maximum:10000,moving:false,cameras:['Camera']},trains:[{id:'8',name:'Perfil <seguro>',camera:'Camera',focuser:'OnStep'}]};
  let liveAge=10,liveStamp=1,liveSequence=0;
  const cameraMock={schemaVersion:1,source:'ekos-camera',simulated:false,ready:true,armed:true,camera:'Fake Camera',cameras:['Fake Camera'],csrf:'fixture',run:null,error:null,queueState:'Invalid',capabilities:{iso:[],formats:[],encodings:[{id:'FITS'}],frameTypes:['LIGHT'],exposure:{min:.001,max:10},liveView:true,liveZoom:[]},live:{supported:true,active:true,owned:true,sequence:1,error:null}};
  ws.onmessage=async event=>{
   const m=JSON.parse(event.data);
   if(m.id&&pending.has(m.id)){const [r,j]=pending.get(m.id);pending.delete(m.id);m.error?j(Error(JSON.stringify(m.error))):r(m.result);return;}
   if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.exception?.description||m.params.exceptionDetails.text);
   if(m.method!=='Fetch.requestPaused')return;
   const {requestId,request}=m.params,url=new URL(request.url);let data={},status=200,type='application/json',body;
   try{
    if(url.pathname.startsWith('/pwa/bridge/')){
     if(request.method!=='GET'){
      const input=JSON.parse(request.postData);posts.push({path:url.pathname,input});
      if(url.pathname.endsWith('/rotator-rotate'))link.native.rotator.angle=input.angle;
      if(url.pathname.endsWith('/goto'))mount.state='complete';
      if(url.pathname.endsWith('/focus/configure'))focus.settings=input.settings;
      if(url.pathname.endsWith('/focus/start')){focus.state='complete';focus.result={quality:'converged'};focus.samples=[{position:480,hfr:4},{position:500,hfr:2},{position:520,hfr:4}];}
      if(url.pathname.endsWith('/focus/day-analyze')){focus.mode='daylight';focus.result={quality:'measured',score:123,metric:'smoothed-gradient-energy'};focus.samples=[];}
      if(url.pathname.endsWith('/focus/day-start')){focus.mode='daylight';focus.result={quality:'converged',score:123};focus.samples=[{position:480,score:70},{position:500,score:123},{position:520,score:70}];}
      data={ok:true,accepted:true};
     }else if(url.pathname.endsWith('/focus'))data=focus;
     else if(url.pathname.endsWith('/mount-link'))data=link;
     else if(url.pathname.endsWith('/mount'))data=mount;
     else if(url.pathname.endsWith('/camera'))data=cameraMock;
     else if(url.pathname.endsWith('/camera/live/status'))data={active:true,sequence:++liveSequence,frameTime:liveStamp,frameAgeMs:liveAge,fps:30,error:null};
     else if(url.pathname.endsWith('/camera/live/stream')){type='image/svg+xml';body=Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="928" height="616"><rect width="928" height="616" fill="#333"/></svg>').toString('base64');}

     else if(url.pathname.endsWith('/polar'))data={schemaVersion:1,source:'polar-three-solves',automaticMountCommands:false,nativeEkosPAH:false,state:'idle',points:[],observer:null,result:null,csrf:'fixture'};
    }else if(request.method!=='GET')status=403;
    else if(url.origin!==new URL(base).origin)status=403;
    else{
     const relative=url.pathname.slice('/pwa/'.length)||'index.html',local=path.resolve(root,relative);
     if(local.startsWith(root+path.sep)&&fs.existsSync(local)&&fs.statSync(local).isFile()){
      type=({'.js':'application/javascript; charset=utf-8','.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json','.svg':'image/svg+xml','.jpg':'image/jpeg','.png':'image/png','.wasm':'application/wasm','.ttf':'font/ttf'})[path.extname(local)]||'application/octet-stream';body=fs.readFileSync(local).toString('base64');
     }else{await send('Fetch.continueRequest',{requestId});return;}
    }
    const responseHeaders=[{name:'Content-Type',value:type}];
    if(url.pathname.endsWith('/camera/live/frame')){
     responseHeaders[0].value='image/jpeg';
     responseHeaders.push({name:'X-Frame-Sequence',value:String(++liveSequence)});
     body=await value("document.createElement('canvas').toDataURL('image/jpeg').split(',')[1]");
    }
    await send('Fetch.fulfillRequest',{requestId,responseCode:status,responseHeaders,body:body||Buffer.from(JSON.stringify(data)).toString('base64')});
   }catch(error){if(!closing)errors.push(String(error));}
  };
  const value=async expression=>{const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||expression);return r.result.value;};
  const until=async expression=>{for(let i=0;i<100;i++){if(await value(expression))return;await wait(100);}throw Error('Timeout '+expression+'; errors: '+errors.join('\n'));};
  await send('Runtime.enable');await send('Fetch.enable',{patterns:[{urlPattern:'*',requestStage:'Request'}]});
  await send('Emulation.setDeviceMetricsOverride',{width:900,height:410,deviceScaleFactor:2.75,mobile:true,screenOrientation:{type:'landscapePrimary',angle:90}});
  await send('Page.navigate',{url:base});
  await until("typeof liveViewUI!=='undefined'&&cameraControl.data?.live?.owned");
  await value('liveViewUI.activate()');
  await until("document.querySelector('#live-image').naturalWidth===928&&!document.querySelector('#live-image').hidden");
  assert.equal(posts.length,0,'opening existing video posted a command');
  await value('Date.now=()=>9999999999999');
  liveStamp=1;
  await wait(1200);
  assert(await value("!document.querySelector('#live-image').hidden"),'old Pi UTC rejected a fresh frame');
  liveStamp=99999999999999;
  await value('Date.now=()=>1');
  await wait(1200);
  assert(await value("!document.querySelector('#live-image').hidden"),'future Pi UTC rejected a fresh frame');
  liveAge=7000;
  await until("document.querySelector('#live-image').hidden");
  liveAge=10;
  await until("!document.querySelector('#live-image').hidden");
  await value("document.querySelector('#live-stop').previousElementSibling.click()");
  await until("!document.querySelector('#live-frames').hidden");
  const drawn=await value("document.querySelector('#live-status').textContent");
  await wait(500);
  assert.notEqual(await value("document.querySelector('#live-status').textContent"),drawn);
  await value("document.querySelector('#live-stop').previousElementSibling.click()");
  await until("document.querySelector('#live-frames').hidden&&!document.querySelector('#live-image').hidden");
  assert.equal(errors.length,0,errors.join('\n'));
  assert.equal(posts.length,0);
  console.log('PASS: Live View visible with Pi/browser UTC mismatch; monotonic stale detection and recovery; zero real commands');
 }finally{closing=true;if(ws?.readyState===1){try{await Promise.race([send('Browser.close'),wait(2000)]);}catch{}ws.close();}browser.kill();
  assert.equal(path.dirname(profile),path.resolve(os.tmpdir()));assert(path.basename(profile).startsWith('astro-direct-ui-'));
  try{fs.rmSync(profile,{recursive:true,force:true,maxRetries:5,retryDelay:100});}catch{console.warn('Temporary browser profile still locked');}
 }
})().catch(error=>{console.error(error);process.exitCode=1;});

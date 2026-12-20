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
  send=(method,params={})=>new Promise((r,j)=>{const id=++sequence;pending.set(id,[r,j]);ws.send(JSON.stringify({id,method,params}));});
  const link={schemaVersion:1,source:'onstep-link',csrf:'fixture',state:'idle',error:null,controlEpoch:1,benchArmed:false,rotatorEnabled:false,
   bluetooth:{available:true,devices:[]},native:{connected:true,driverReady:true,moving:false,tracking:false,parked:false,controllerError:'None',rates:['0','1'],rateLabels:['1x','Max'],
    diagnostics:{controllerFault:null,rotatorReason:null},rotator:{supported:true,zeroSupported:true,angle:10,minimum:-90,maximum:90,state:'Ok'}}};
  const mount={schemaVersion:1,source:'ekos-mount',simulated:false,csrf:'fixture',ready:true,armed:true,state:'idle',error:null,
   mount:{device:'Fixture',parked:false,slewStatus:0,raHoursEOD:5,decDegreesEOD:0,altitude:45,azimuth:180,limits:[20,85],limitsEnabled:true,hourAngle:0}};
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
      data={ok:true,accepted:true};
     }else if(url.pathname.endsWith('/mount-link'))data=link;
     else if(url.pathname.endsWith('/mount'))data=mount;
     else if(url.pathname.endsWith('/camera'))data={schemaVersion:1,source:'ekos-camera',simulated:false,ready:false,armed:false,cameras:[],csrf:'fixture',run:null,error:'ekos-not-ready',live:{active:false}};
     else if(url.pathname.endsWith('/polar'))data={schemaVersion:1,source:'polar-three-solves',automaticMountCommands:false,nativeEkosPAH:false,state:'idle',points:[],observer:null,result:null,csrf:'fixture'};
    }else if(request.method!=='GET')status=403;
    else if(url.origin!==new URL(base).origin)status=403;
    else{
     const relative=url.pathname.slice('/pwa/'.length)||'index.html',local=path.resolve(root,relative);
     if(local.startsWith(root+path.sep)&&fs.existsSync(local)&&fs.statSync(local).isFile()){
      type=({'.js':'application/javascript; charset=utf-8','.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json','.svg':'image/svg+xml','.jpg':'image/jpeg','.png':'image/png','.wasm':'application/wasm','.ttf':'font/ttf'})[path.extname(local)]||'application/octet-stream';body=fs.readFileSync(local).toString('base64');
     }else{await send('Fetch.continueRequest',{requestId});return;}
    }
    await send('Fetch.fulfillRequest',{requestId,responseCode:status,responseHeaders:[{name:'Content-Type',value:type}],body:body||Buffer.from(JSON.stringify(data)).toString('base64')});
   }catch(error){if(!closing)errors.push(String(error));}
  };
  const value=async expression=>{const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||expression);return r.result.value;};
  const until=async expression=>{for(let i=0;i<100;i++){if(await value(expression))return;await wait(100);}throw Error('Timeout '+expression+'; errors: '+errors.join('\n'));};
  await send('Runtime.enable');await send('Fetch.enable',{patterns:[{urlPattern:'*',requestStage:'Request'}]});
  await send('Emulation.setDeviceMetricsOverride',{width:900,height:410,deviceScaleFactor:2.75,mobile:true,screenOrientation:{type:'landscapePrimary',angle:90}});
  await send('Page.navigate',{url:base});
  await until("typeof rotatorUI!=='undefined'&&typeof mountLinkUI!=='undefined'&&typeof mountControlUI!=='undefined'");
  assert.equal(posts.length,0,'startup sent command');
  assert(await value("!document.querySelector('#reticle-button')&&!document.querySelector('#coordinates-button')"));
  await value("document.querySelector('#framing-button').click();rotatorUI.refresh()");
  assert(await value("document.querySelector('#reticle').parentElement.id==='fov-frame'&&!document.querySelector('#reticle').hidden"));
  assert(await value("!document.querySelector('#rotator-enable')&&!document.querySelector('#rotator-free')&&!document.querySelector('#rotation-confirm').disabled"));
  await value("desired(30);document.querySelector('#rotation-confirm').click()");
  await until("document.querySelector('#reported-readout').textContent.includes('30')");
  assert.equal(posts.filter(p=>p.path.endsWith('/rotator-rotate')).length,1);
  await value('mountLinkUI.openMotors()');await until("document.querySelector('[data-link-direction]')&&!document.querySelector('[data-link-direction]').disabled");
  assert(await value("!document.querySelector('#link-arm')&&!document.querySelector('#link-bench-check')"));
  await value("document.querySelector('[data-link-direction=east]').click()");await until("!document.querySelector('[data-link-direction]').disabled");
  assert.equal(posts.filter(p=>p.path.endsWith('/jog')).length,1);
  await value("globalThis.gpsObserverForControl=()=>({latitude:-30,longitude:0,height:0});state.target={designation:'Fixture',ra:5,dec:0,frame:'J2000'};mountControlUI.open()");
  await until("document.querySelector('#real-mount-goto')&&!document.querySelector('#real-mount-goto').disabled");
  assert(await value("!document.querySelector('#real-mount-arm')&&!document.querySelector('#real-mount-lat')"));
  await value("document.querySelector('#real-mount-goto').click()");await until("document.querySelector('#real-mount-status')&&!document.querySelector('#real-mount-goto').disabled");
  assert.equal(posts.filter(p=>p.path.endsWith('/mount/goto')).length,1);
  assert(!posts.some(p=>p.path.endsWith('/arm')||p.path.endsWith('/rotator-arm')),'automatic unlock command');
  link.native.connected=false;mount.ready=false;
  await value('openFraming();rotatorUI.refresh()');assert(await value("document.querySelector('#rotation-confirm').disabled"));
  await value('mountLinkUI.openMotors();mountLinkUI.refresh()');await until("document.querySelector('[data-link-direction]').disabled");
  await value('mountControlUI.open();mountControlUI.refresh()');await until("document.querySelector('#real-mount-goto').disabled");
  await value('globalThis.gpsObserverForControl=()=>null;polarAlignmentUI.open()');
  await until("document.querySelector('#polar-lat')&&!document.querySelector('#polar-lat').disabled");
  assert(await value("document.querySelector('#polar-lon')&&!document.querySelector('#polar-panel .profile-notice')"));
  await send('Emulation.setDeviceMetricsOverride',{width:1366,height:768,deviceScaleFactor:1,mobile:false});
  await value('openFraming()');
  assert(await value("(()=>{const a=document.querySelector('#reticle').getBoundingClientRect(),b=document.querySelector('#fov-frame').getBoundingClientRect();return Math.abs(a.left+a.width/2-b.left-b.width/2)<1&&Math.abs(a.top+a.height/2-b.top-b.height/2)<1})()"));
  const centered="(()=>{const a=document.querySelector('#fov-frame').getBoundingClientRect(),b=document.querySelector('#stage').getBoundingClientRect();return Math.abs(a.left+a.width/2-b.left-b.width/2)<1&&Math.abs(a.top+a.height/2-b.top-b.height/2)<1})()";
  await value("planningState.field={ra:2,dec:60};planetariumState.view.setCenter(7,10);positionImage()");assert(await value(centered),'field followed stored celestial position');
  const angle=await value('rotation.desiredAngle');await value('planetariumState.view.setCenter(8,15);positionImage()');assert(await value(centered));assert.equal(await value('rotation.desiredAngle'),angle);
  assert(await value("!document.querySelector('#frame-compose')&&!document.querySelector('#frame-point')"));
  await value("beginPlanning('field')");assert.equal(await value('planningState.mode'),null,'field drag mode still entered');
  const wide=await value("document.querySelector('#fov-frame').style.width");await value('state.focal=100;refreshRotation();positionImage()');
  assert(parseFloat(await value("document.querySelector('#fov-frame').style.width"))<parseFloat(wide),'focal length no longer adjusts field');assert(await value(centered));
  await send('Emulation.setDeviceMetricsOverride',{width:900,height:410,deviceScaleFactor:2.75,mobile:true,screenOrientation:{type:'landscapePrimary',angle:90}});
  await send('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:2});
  await value('openFraming(true);desired(0);positionImage()');
  const point=await value("(()=>{const r=document.querySelector('#fov-frame').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()"),beforeGestures=posts.length;
  const touch=(type,points)=>send('Input.dispatchTouchEvent',{type,touchPoints:points.map(([id,x,y])=>({id,x,y,radiusX:3,radiusY:3,force:1}))});
  await touch('touchStart',[[1,point.x,point.y]]);await touch('touchMove',[[1,point.x+15,point.y+10]]);await touch('touchEnd',[]);
  assert(await value(centered),'single finger moved the field');assert.equal(await value('rotation.desiredAngle'),0);
  await touch('touchStart',[[1,point.x-25,point.y],[2,point.x+25,point.y]]);
  await touch('touchMove',[[1,point.x-25,point.y-15],[2,point.x+25,point.y+15]]);await touch('touchEnd',[]);
  assert(Math.abs(await value('rotation.desiredAngle'))>1,'two-finger rotation lost');assert(await value(centered));assert.equal(posts.length,beforeGestures,'gesture sent hardware command');
  await value('leavePlanetarium()');await until("document.querySelector('#fov-frame').hidden");
  await value("document.querySelector('#stage').classList.add('live-mode');syncFrameVisibility()");assert(await value("!document.querySelector('#fov-frame').hidden"));assert(await value(centered));
  await value("document.querySelector('#stage').classList.remove('live-mode');document.querySelector('#stage').classList.add('capture-preview-mode')");
  await until("document.querySelector('#fov-frame').hidden&&document.querySelector('#framing-panel').hidden");
  assert(await value("getComputedStyle(document.querySelector('#fov-frame')).display==='none'&&document.querySelector('#framing-button').disabled"));
  await value("document.querySelector('#stage').classList.remove('capture-preview-mode');showPlanetarium()");await until("!document.querySelector('#fov-frame').hidden");assert(await value(centered));
  assert.equal(errors.length,0,errors.join('\n'));
  console.log('PASS 900x410: fixed field reticle; removed rail/unlock controls; direct rotate/jog/GoTo; disconnected blocked; zero hardware requests');
 }finally{closing=true;if(ws?.readyState===1){try{await Promise.race([send('Browser.close'),wait(2000)]);}catch{}ws.close();}browser.kill();
  assert.equal(path.dirname(profile),path.resolve(os.tmpdir()));assert(path.basename(profile).startsWith('astro-direct-ui-'));
  try{fs.rmSync(profile,{recursive:true,force:true,maxRetries:5,retryDelay:100});}catch{console.warn('Temporary browser profile still locked');}
 }
})().catch(error=>{console.error(error);process.exitCode=1;});

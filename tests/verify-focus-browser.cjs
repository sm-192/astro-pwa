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
  const focus={csrf:'fixture',state:'idle',active:false,error:null,samples:[],result:null,settings:null,hardware:{position:500,relative:-50,session:42,micronsPerStep:2,minimum:0,maximum:10000,moving:false,cameras:['Camera']},trains:[{id:'8',name:'Perfil <seguro>',camera:'Camera',focuser:'OnStep'}]};
  let overload=false;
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
      if(url.pathname.endsWith('/focus/star-analyze')){focus.mode='stars';focus.result={quality:'measured',stars:1,hfr:2.1,fwhm:4.2,savedImage:true};focus.samples=[];}
      if(url.pathname.endsWith('/focus/recenter')){focus.hardware.position=5000;focus.hardware.relative=0;}
      if(url.pathname.endsWith('/focus/start')){focus.state='complete';focus.result={quality:'converged'};focus.samples=[{position:480,hfr:4},{position:500,hfr:2},{position:520,hfr:4}];}
      if(url.pathname.endsWith('/focus/day-analyze')){focus.mode='daylight';focus.result={quality:'measured',score:123,metric:'smoothed-gradient-energy'};focus.samples=[];}
      if(url.pathname.endsWith('/focus/day-start')){focus.mode='daylight';focus.result={quality:'converged',score:123};focus.samples=[{position:480,score:70},{position:500,score:123},{position:520,score:70}];}
      data={ok:true,accepted:true,job:input.requestId};
     }else if(overload&&['/pwa/bridge/focus','/pwa/bridge/mount'].includes(url.pathname)){status=429;data={error:'busy'};}
     else if(url.pathname.endsWith('/health'))data={realOnly:true};
     else if(url.pathname.endsWith('/focus'))data={...focus,source:'ekos-focus',simulated:false};
     else if(url.pathname.endsWith('/session/profiles'))data={items:[{id:3,name:'OnstepX',editable:true,ccd:'Canon',mount:true,primary:1,trains:[{id:1,name:'55 mm',camera:'EOS',focus:true,scope:'55 mm'}]}],scopes:['55 mm'],ccds:['Canon'],revision:'v1',csrf:'fixture'};
     else if(url.pathname.endsWith('/session'))data={schemaVersion:1,source:'ekos-session',realOnly:true,profiles:[{name:'Simulators',eligible:false,reason:'simulator-not-allowed'},{name:'OnstepX',eligible:true,serverMode:'existing',attachOnly:true,drivers:[]}],selectedProfile:'OnstepX',ekosStatus:2,indiStatus:1};
     else if(url.pathname.endsWith('/mount-link'))data=link;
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
  await send('Emulation.setDeviceMetricsOverride',{width:900,height:410,deviceScaleFactor:Number(process.env.FOCUS_TEST_DPR||2.75),mobile:true,screenOrientation:{type:'landscapePrimary',angle:90}});
  // FOCUS_TEST_DPR=1 reduces the load on hosts using software rendering.
  await send('Page.navigate',{url:base});
  await until("typeof focusUI!=='undefined'");
  await until("document.querySelector('#connection-button span').textContent==='Pi online'");
  await value("document.querySelector('#connection-button').click()");
  await until("document.querySelector('#session-profile')?.value==='OnstepX'");
  assert.equal(await value("document.querySelector('#session-profile').options.length"),1);
  assert(await value("document.querySelector('#session-status').textContent.includes('Foco')"));
  assert(await value("document.querySelector('#session-status').textContent.includes('Ekos ativo')&&!document.querySelector('#session-status').textContent.includes('parcial')"));
  await value("document.querySelector('#utility-close').click()");
  assert.equal(posts.length,0);
  await value("document.querySelector('#focus-button').click()");
  await until("document.querySelector('#focus-train')?.options.length===1");
  const originalTrains=focus.trains;
  focus.trainError='ekos-not-ready';focus.trains=[];
  await value("focusUI.refresh()");
  await until("document.querySelector('#focus-status').textContent.includes('leitura')&&document.querySelector('[data-focus-jog=out]').disabled");
  assert(await value("document.querySelector('#focus-position').textContent==='-50'&&!document.querySelector('#focus-stop').disabled"));
  focus.hardware.directManual=true;
  await value("focusUI.refresh()");
  await until("document.querySelector('#focus-status').textContent.includes('Foco manual')&&[...document.querySelectorAll('[data-focus-jog]')].every(e=>!e.disabled)");
  assert(await value("['start','measure','save'].every(k=>document.querySelector('#focus-'+k).disabled)&&!document.querySelector('#focus-stop').disabled"));
  delete focus.hardware.directManual;
  focus.trainError=null;focus.trains=originalTrains;
  await value("focusUI.refresh()");
  await until("document.querySelector('#focus-train').options.length===1&&!document.querySelector('[data-focus-jog=out]').disabled");
  overload=true;
  await value("cameraControl.failure='busy';Promise.all([focusUI.refresh(),mountControlUI.refresh()])");
  await until("document.querySelector('[data-focus-jog=out]').disabled&&document.querySelector('#focus-status').textContent.includes('ocupado')");
  assert(await value("!document.querySelector('#focus-stop').disabled&&document.querySelector('#connection-button span').textContent==='Pi online'"));
  overload=false;
  await value("cameraControl.failure=null;Promise.all([focusUI.refresh(),mountControlUI.refresh()])");
  await until("!document.querySelector('[data-focus-jog=out]').disabled&&!document.querySelector('#focus-status').textContent.includes('ocupado')");
  assert.equal(posts.length,0,'opening focus sent a command');
  assert(await value("document.querySelector('#focus-start').disabled"));
  assert(await value("!document.querySelector('#focus-advanced').open&&!document.querySelector('#focus-configuration').open"));
  assert(await value("document.querySelector('#focus-step').value==='1'&&document.querySelector('#focus-stop').offsetWidth>0"));
  await value("cameraControl.data.ready=true;cameraControl.data.armed=true;cameraControl.data.camera='Camera';cameraControl.data.live={active:true,owned:false};focusUI.refresh()");
  assert(await value("document.querySelector('[data-focus-jog=out]').disabled"));
  await value("cameraControl.data.live.owned=true;focusUI.refresh()");
  assert(await value("!document.querySelector('[data-focus-jog=out]').disabled&&document.querySelector('#focus-save').disabled"));
  await value("cameraControl.data.live={active:false,owned:false};focusUI.refresh()");
  await value("document.querySelector('[data-focus-jog=out]').click()");
  await until("!document.querySelector('[data-focus-jog=out]').disabled");
  assert.equal(posts.at(-1).path,'/pwa/bridge/focus/nudge');assert.equal(posts.at(-1).input.steps,1);
  assert.equal(posts.at(-1).input.session,42);
  assert(await value("document.querySelector('#focus-position').textContent==='-50'"));
  const point=await value("(()=>{const b=document.querySelector('[data-focus-jog=in]');b.scrollIntoView({block:'center'});const r=b.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()");
  const touch=type=>send('Input.dispatchTouchEvent',{type,touchPoints:type==='touchStart'?[point]:[]});
  const choose=step=>value("(()=>{const s=document.querySelector('#focus-step');s.value='"+step+"';s.dispatchEvent(new Event('change'));return s.value})()");
  for(const steps of [10,100,300]){
   assert.equal(await choose(steps),String(steps));
   const before=posts.length;
   await touch('touchStart');
   await wait(440);
   assert.equal(posts.length,before,'fixed increment sent on pointerdown');
   await touch('touchEnd');
   await until("!document.querySelector('#focus-step').disabled");
   assert.equal(posts.length,before+1);
   assert.equal(posts.at(-1).path,'/pwa/bridge/focus/nudge');
   assert.equal(posts.at(-1).input.steps,steps);
  }
  await choose('hold');
  for(const end of ['touchEnd','touchCancel','blur']){
   const index=posts.length;
   await touch('touchStart');
   await until("document.querySelector('[data-focus-jog=out]').disabled");
   for(let i=0;i<30&&posts.slice(index).filter(e=>e.path.endsWith('/renew')).length<2;i++)await wait(50);
   if(end==='blur')await value("window.dispatchEvent(new Event('blur'))");
   await touch(end==='blur'?'touchEnd':end);
   await until("!document.querySelector('[data-focus-jog=out]').disabled");
   const events=posts.slice(index);
   assert(events[0].path.endsWith('/focus/hold'));
   assert.equal(events[0].input.direction,'in');
   assert(events.filter(e=>e.path.endsWith('/renew')).length>=2,end+' '+events.map(e=>e.path).join(',')+' '+await value("document.querySelector('#focus-status').textContent"));
   assert(events.at(-1).path.endsWith('/release'));
   assert(events.slice(1).every(e=>e.input.job===events[0].input.requestId));
  }
  await choose(1);
  const beforeTap=posts.length;
  // Queue both ends of the tap without waiting for a CDP round trip.
  await Promise.all([touch('touchStart'),touch('touchEnd')]);await wait(350);
  assert.equal(posts.length,beforeTap+1,posts.slice(beforeTap).map(p=>p.path).join(','));
  assert.equal(posts.at(-1).input.steps,1);
  await until("!document.querySelector('#focus-zero').disabled");
  await value("document.querySelector('#focus-zero').click()");
  await until("!document.querySelector('#focus-zero').disabled");
  assert.equal(posts.at(-1).path,'/pwa/bridge/focus/zero');
  assert(await value("document.querySelector('#focus-center').hidden"));
  // Flush any status poll already in flight with the previous fixture.
  const reread=()=>value('focusUI.refresh().then(()=>focusUI.refresh())');
  focus.hardware.position=9;focus.hardware.relative=-91;focus.hardware.canCenter=true;
  await reread();
  assert(await value("!document.querySelector('[data-focus-jog=in]').disabled&&document.querySelector('#focus-margin').textContent.includes('9')"));
  const noGesture=posts.length;
  focus.hardware.autoCenter=true;
  for(const [position,direction] of [[0,'in'],[10000,'out']]){
   focus.hardware.position=position;
   await reread();
   assert(await value("!document.querySelector('[data-focus-jog="+direction+"]').disabled&&!document.querySelector('#focus-margin').textContent"));
   assert.equal(posts.length,noGesture);
  }
  await choose(300);
  assert(await value("!document.querySelector('[data-focus-jog=out]').disabled"));
  await choose(1);
  focus.hardware.position=0;focus.hardware.autoCenter=false;
  await reread();
  assert(await value("document.querySelector('[data-focus-jog=in]').disabled"));
  focus.hardware.position=9;focus.hardware.autoCenter=true;
  await reread();
  await value("document.querySelector('#focus-advanced > summary').click()");
  const prior=posts.length;
  await value("document.querySelector('#focus-center').click()");
  assert(await value("document.querySelector('#focus-center-dialog').open"));
  await value("document.querySelector('#focus-center-cancel').click()");
  assert.equal(posts.length,prior);
  await value("document.querySelector('#focus-center').click();document.querySelector('#focus-center-confirm').click()");
  await until("document.querySelector('#focus-center').hidden&&!document.querySelector('[data-focus-jog=in]').disabled");
  assert.equal(posts.length,prior+1);
  assert.equal(posts.at(-1).path,'/pwa/bridge/focus/recenter');
  assert.equal(posts.at(-1).input.position,9);
  assert.equal(posts.at(-1).input.confirmCenter,true);
  await value("document.querySelector('#focus-advanced > summary').click()");
  focus.hardware.position=500;await reread();
  posts.length=0;
  await value("document.querySelector('#focus-advanced > summary').click();document.querySelector('#focus-configuration > summary').click()");

  await value("document.querySelector('[name=minimum]').value=100;document.querySelector('[name=maximum]').value=1000;document.querySelector('[name=step]').value=10;document.querySelector('[name=travel]').value=40;document.querySelector('[name=tolerance]').value=5;document.querySelector('#focus-camera').value='Camera';document.querySelector('#focus-settings').requestSubmit()");
  await until("!document.querySelector('#focus-start').disabled");
  assert(await value("document.querySelector('#focus-day-exposure').offsetWidth>0"));
  assert.equal(posts.length,1);assert(posts[0].path.endsWith('/focus/configure'));
  await value("document.querySelector('[data-focus-jog=out]').click()");
  await until("!document.querySelector('[data-focus-jog=out]').disabled");
  assert.equal(posts.at(-1).input.steps,1);assert.equal(posts.at(-1).input.direction,'out');
  await value("cameraControl.data.ready=true;cameraControl.data.armed=true;cameraControl.data.camera='Camera';document.querySelector('#focus-start').click()");
  await until("document.querySelector('#focus-samples').textContent==='3'&&!document.querySelector('#focus-mode').disabled");
  assert.equal(posts.filter(p=>p.path.endsWith('/focus/start')).length,1);
  assert(await value("document.querySelector('#focus-curve').querySelectorAll('circle').length===3"));
  assert(!posts.some(p=>/\/(arm|enable)$/.test(p.path)));
  await value("document.querySelector('#focus-path').value='test/light/star.fits';document.querySelector('#focus-path').dispatchEvent(new Event('input'));document.querySelector('#focus-analyze').click()");
  await until("document.querySelector('#focus-status').textContent.includes('1 estrela · FWHM 4,2 px')&&!document.querySelector('#focus-mode').disabled");
  assert.equal(posts.at(-1).path,'/pwa/bridge/focus/star-analyze');
  assert(!('session' in posts.at(-1).input));
  await value("document.querySelector('#focus-mode').value='daylight';document.querySelector('#focus-mode').dispatchEvent(new Event('change'));document.querySelector('#focus-path').value='test/light/day.fits';document.querySelector('#focus-path').dispatchEvent(new Event('input'));document.querySelector('#focus-analyze').click()");
  await until("document.querySelector('#focus-hfr').textContent==='123'&&!document.querySelector('#focus-mode').disabled");
  assert.equal(posts.filter(p=>p.path.endsWith('/focus/day-analyze')).length,1);
  assert.equal(posts.at(-1).input.roi,.5);
  await value("cameraControl.data.ready=true;cameraControl.data.armed=true;cameraControl.data.camera='Camera';document.querySelector('#focus-start').click()");
  await until("document.querySelector('#focus-curve').querySelectorAll('circle').length===3&&document.querySelector('#focus-samples').textContent==='3'");
  assert.equal(posts.filter(p=>p.path.endsWith('/focus/day-start')).length,1);
  assert.equal(posts.at(-1).input.settings.encoding,'FITS');
  assert.equal(posts.at(-1).input.settings.exposure,.01);
  focus.hardware=null;focus.error='focus-device-unavailable';
  await reread();
  await until("document.querySelector('#focus-position').textContent==='—'");
  assert(await value("document.querySelector('#focus-start').disabled&&document.querySelector('[data-focus-jog=in]').disabled&&document.querySelector('#focus-center').hidden"));
  await send('Emulation.setDeviceMetricsOverride',{width:1366,height:768,deviceScaleFactor:1,mobile:false});
  assert(await value("document.querySelector('#focus-controls').getBoundingClientRect().width>200"));
  await value("openProfiles();document.querySelector('#profile-copy').click()");
  assert(await value("document.querySelector('#profile-name').value.endsWith('cópia')&&document.querySelector('#profile-camera').value!==''"));
  const previous=await value("JSON.stringify(profiles.active())");
  await value("document.querySelector('#profile-name').value='Lente 250';document.querySelector('#profile-focal').value=250;document.querySelector('#profile-form').requestSubmit()");
  assert(await value("profiles.active().focalLength===250&&profiles.list().length===2"));
  assert.equal(await value("JSON.stringify(profiles.list()[0])"),previous);
  await value("nativeProfilesUI.open('OnstepX')");
  await until("document.querySelector('#ep-focus')?.checked");
  const before=posts.length;
  await value("document.querySelector('#ep-delete').click();document.querySelector('#ep-cancel').click()");
  assert.equal(posts.length,before);
  await value("document.querySelector('#ep-copy').click();document.querySelector('#ep-rotator').click();document.querySelector('#ep-save').click()");
  assert(await value("document.querySelector('#ep-dialog').open"));
  assert.equal(posts.length,before);
  await value("document.querySelector('#ep-confirm').click()");
  await until("!!document.querySelector('#session-edit')");
  assert.equal(posts.at(-1).path,'/pwa/bridge/session/profile');
  assert.equal(posts.at(-1).input.operation,'create');
  assert.equal(posts.at(-1).input.profile.focus,true);
  assert.equal(posts.at(-1).input.profile.rotator,true);
  assert.equal(posts.at(-1).input.profile.camera,'EOS');
  assert.equal(errors.length,0,errors.join('\n'));
  console.log('PASS: foco mobile/desktop; abrir sem POST, calibrar, passos, HFR, curva e bloqueio desconectado; ponte totalmente simulada');
 }finally{closing=true;if(ws?.readyState===1){try{await Promise.race([send('Browser.close'),wait(2000)]);}catch{}ws.close();}browser.kill();
  assert.equal(path.dirname(profile),path.resolve(os.tmpdir()));assert(path.basename(profile).startsWith('astro-direct-ui-'));
  try{fs.rmSync(profile,{recursive:true,force:true,maxRetries:5,retryDelay:100});}catch{console.warn('Temporary browser profile still locked');}
 }
})().catch(error=>{console.error(error);process.exitCode=1;});

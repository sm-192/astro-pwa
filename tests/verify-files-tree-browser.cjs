'use strict';
// Modified local frontend + static Pi assets. Every bridge request is mocked;
// no POST or equipment query is allowed to reach the Pi.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),{spawn}=require('node:child_process'),assert=require('node:assert/strict');
const base=process.env.ASTROBERRY_PREVIEW_URL||'http://192.168.18.18/pwa/';
const wait=ms=>new Promise(r=>setTimeout(r,ms)),root=path.resolve(__dirname,'../frontend');
(async()=>{
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),'astro-files-ui-'));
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
  const folder=(name,path)=>({name,path,kind:'directory',size:null,modified:Date.now(),busy:false});
 const image=(name,path,busy=false)=>({name,path,kind:'file',size:123456,modified:Date.now(),busy});
 const listing={'':[folder('m42_24112026','m42_24112026'),folder('vazia','vazia'),folder('erro','erro'),image('root.fits','root.fits')],m42_24112026:[folder('light','m42_24112026/light')],'m42_24112026/light':[folder('sessao','m42_24112026/light/sessao')],'m42_24112026/light/sessao':[image('light-m42.fits','m42_24112026/light/sessao/light-m42.fits'),image('busy.fits','m42_24112026/light/sessao/busy.fits',true),image('<img onerror=evil>.fits','m42_24112026/light/sessao/unsafe.fits')],vazia:[],erro:[]};
 const reads=[];let failures=0;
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
     }else if(url.pathname==='/pwa/bridge/files'){const name=url.searchParams.get('path')||'';reads.push(name);if(name==='erro'&&failures++===0){status=500;data={error:'folder-unavailable'};}else data={path:name,root:'Astroberry-Capturas',entries:listing[name]||[]};}
     else if(url.pathname.startsWith('/pwa/bridge/files/')){throw Error('unexpected file request '+url.pathname);}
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
  await send('Emulation.setDeviceMetricsOverride',{width:900,height:410,deviceScaleFactor:2.75,mobile:true,screenOrientation:{type:'landscapePrimary',angle:90}});
  await send('Page.navigate',{url:base});
  await until("typeof captureFilesUI!=='undefined'");
  await value("document.querySelector('#files-button').click()");
  await until("document.querySelector('#files-tree .file-row[data-path=\"root.fits\"]')");
  assert(await value("!document.querySelector('#files-list')&&!document.querySelector('#utility-body').textContent.includes('listados abaixo')"));
  async function expand(name){await value(`document.querySelector('#files-tree summary[data-path="${name}"]').click()`);}
  await expand('vazia');await until("document.querySelector('summary[data-path=\"vazia\"]').parentElement.textContent.includes('Pasta vazia')");
  assert(await value("document.querySelector('#files-folder').disabled"));
  await expand('m42_24112026');await until("document.querySelector('summary[data-path=\"m42_24112026/light\"]')");
  await expand('m42_24112026/light');await until("document.querySelector('summary[data-path=\"m42_24112026/light/sessao\"]')");
  await expand('m42_24112026/light/sessao');await until("document.querySelector('.file-row[data-path$=\"/light-m42.fits\"]')");
  assert(await value("!document.querySelector('summary[data-path=\"m42_24112026/light/sessao\"]').parentElement.textContent.includes('Pasta vazia')"));
  assert(await value("document.querySelector('.file-row[data-path$=\"/busy.fits\"] input').disabled"));
  assert(await value("!document.querySelector('#files-tree img')"),'filename became HTML');
  await value("document.querySelector('.file-row[data-path$=\"/light-m42.fits\"] button').scrollIntoView({block:'nearest'});document.querySelector('.file-row[data-path$=\"/light-m42.fits\"] button').click()");
  assert(await value("document.querySelector('#files-detail').open"));
  assert.equal(await value("document.querySelector('#files-detail-title').textContent"),'light-m42.fits');
  assert(await value("document.querySelector('#files-detail-download').href.includes('/pwa/bridge/files/download?path=')"));
  await value("document.querySelector('#files-detail-close').click()");
  await value("document.querySelector('.file-row[data-path$=\"/light-m42.fits\"] input').click()");
  assert(await value("!document.querySelector('#files-selection').disabled&&document.querySelector('#files-selection').textContent.includes('(1)')"));
  await value("document.querySelector('.file-row[data-path$=\"/busy.fits\"] button').click()");
  assert(await value("document.querySelector('#files-detail-download').hidden&&document.querySelector('#files-detail-preview').disabled"));
  await value("document.querySelector('#files-detail-close').click()");
  await expand('erro');await until("document.querySelector('summary[data-path=\"erro\"]').parentElement.querySelector('.file-retry')");
  await value("document.querySelector('summary[data-path=\"erro\"]').parentElement.querySelector('.file-retry').click()");
  await until("document.querySelector('summary[data-path=\"erro\"]').parentElement.textContent.includes('Pasta vazia')");
  assert.equal(reads.filter(p=>p==='erro').length,2,'error cached instead of retry');
  assert.equal(reads.filter(p=>p==='m42_24112026/light/sessao').length,1,'duplicate folder request');
  await value("document.querySelector('#files-refresh').click()");
  await until("document.querySelector('.file-row[data-path$=\"/light-m42.fits\"]')");
  assert(await value("document.querySelector('#files-selection').disabled"));
  assert(await value("document.querySelector('#files-tree').scrollWidth<=document.querySelector('#files-tree').clientWidth+1"));
  await send('Emulation.setDeviceMetricsOverride',{width:1366,height:768,deviceScaleFactor:1,mobile:false});
  assert.equal(posts.length,0,'browsing triggered a command');assert.equal(errors.length,0,errors.join('\n'));
  console.log('PASS inline files/folders, truthful empty state, retry, refresh expansion, selection, busy protection, safe names, modal details, mobile/desktop; all bridge requests mocked');
 }finally{closing=true;if(ws?.readyState===1){try{await Promise.race([send('Browser.close'),wait(2000)]);}catch{}ws.close();}browser.kill();
  assert.equal(path.dirname(profile),path.resolve(os.tmpdir()));assert(path.basename(profile).startsWith('astro-files-ui-'));
  try{fs.rmSync(profile,{recursive:true,force:true,maxRetries:5,retryDelay:100});}catch{console.warn('Temporary browser profile still locked');}
 }
})().catch(error=>{console.error(error);process.exitCode=1;});

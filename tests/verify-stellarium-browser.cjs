/* Integração com eventos touch confiáveis via CDP, sem servidor e sem hardware. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),{pathToFileURL}=require('node:url'),{spawn}=require('node:child_process'),assert=require('node:assert/strict');
const previewUrl=process.env.ASTROBERRY_PREVIEW_URL||'http://192.168.18.8:8766/pwa/';const previewOrigin=new URL(previewUrl).origin;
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
 assert.equal(await value("document.querySelector('#battery-percent').textContent"),'—%');
 assert(await value("document.querySelector('#battery-button').parentElement.classList.contains('image-info')"),'Bateria fora da faixa inferior');
 assert.equal(await value("(()=>{const b=document.querySelector('#battery-button'),r=b.getBoundingClientRect();return document.elementFromPoint(r.left+r.width/2,r.top+r.height/2)?.closest('button')?.id})()"),'battery-button','Bateria inferior nao recebe toque');
 await value("document.querySelector('#battery-button').click();document.querySelector('#battery-demo-enabled').checked=true;document.querySelector('#battery-demo-enabled').dispatchEvent(new Event('change'));document.querySelector('#battery-demo-range').value=5;document.querySelector('#battery-demo-range').dispatchEvent(new Event('input'))");
 assert.equal(await value("document.querySelector('#battery-percent').textContent"),'5%');assert(await value("document.querySelector('#battery-button').classList.contains('battery-critical')"));
 await value("document.querySelector('#battery-demo-enabled').checked=false;document.querySelector('#battery-demo-enabled').dispatchEvent(new Event('change'));document.querySelector('#utility-close').click();document.querySelector('#atlas-button').click()");await wait(300);
 for(let i=0;i<200;i++){if(await value('stellariumState.active&&stellariumState.renderer.frames>15'))break;await wait(100);}
 assert(await value('stellariumState.active'),'Stellarium real nao iniciou');
 assert.equal(await value('stellariumState.renderer.status'),'ready');
 assert.equal(await value('stellariumState.renderer.module.core.projection'),2,'Projecao nao e a estereografica nativa');
 assert.equal(await value("document.querySelector('#stellarium-canvas').width"),2475,'Canvas nativo nao usa densidade 2.75x');
 assert.equal(await value("document.querySelector('#planetarium-canvas').width"),2475,'Sobreposicao de baixa resolucao');
 const point=await value("(()=>{const r=document.querySelector('#stage').getBoundingClientRect();return {x:r.width/2,y:r.top+r.height*.35}})()");
 assert.equal(await value(`document.elementFromPoint(${point.x},${point.y}).id`),'planetarium-canvas','Campo interceptou navegacao');
 const initial=await value('planetariumState.view.ra'),touch=(type,points)=>send('Input.dispatchTouchEvent',{type,touchPoints:points.map(([id,x,y])=>({id,x,y,radiusX:3,radiusY:3,force:1}))});
 // Objeto desenhado somente pelo motor: inexistente no catalogo reduzido da PWA.
 const nativeFrame=await value('stellariumState.renderer.frames');
 await value("(()=>{const m=stellariumState.renderer.module,p=planetariumState.view.unproject(650,140);window.__qaLayer=m.createLayer({id:'qa-native-layer',z:7,visible:true});window.__qaStar=m.createObj('star',{id:'qa-native-star',names:['NAME QA Native Star'],types:['*'],model_data:{ra:p.ra*15,de:p.dec,Vmag:0}});__qaStar.update();__qaLayer.add(__qaStar);requestSkyDraw()})()");
 for(let i=0;i<80;i++){if(await value('stellariumState.renderer.frames')>nativeFrame+8)break;await wait(100);}
 await touch('touchStart',[[0,650,182]]);await touch('touchEnd',[]);await wait(150);
 if(!await value('planetariumState.preview')){console.log('PICK DIAGNOSTIC',await value("(()=>{const r=stellariumState.renderer.objectRecord(__qaStar);return {record:r,screen:r?planetariumState.view.project(r.ra,r.dec):null,native:stellariumState.renderer.module.core.selection?.id,hit:document.elementFromPoint(650,182)?.id,errors:window.labErrors}})()"));const image=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(__dirname,'../docs/pick-debug.png'),Buffer.from(image.data,'base64'));}
 assert(await value("planetariumState.preview?.id.startsWith('STEL:')"),'Toque nao selecionou objeto nativo fora do catalogo local');
 assert(await value("planetariumState.preview.name.includes('QA Native Star')"),'Selecionou outro objeto em vez da estrela de teste');
 assert.equal(await value('targetSession.selected'),null,'Inspecao nativa fez selecao de sessao automatica');
 await value("document.querySelector('#sky-use').click();document.querySelector('#sky-goto').click()");await wait(700);assert(await value("targetSession.pointed?.simulated===true"),'Novo alvo nao integra GoTo simulado');
 await value("document.querySelector('#sky-object-close').click()");
 await value("window.__lookCalls=0;window.__lookOriginal=stellariumState.renderer.module.lookAt;stellariumState.renderer.module.lookAt=function(...a){window.__lookCalls++;return window.__lookOriginal(...a)}");
 await touch('touchStart',[[0,point.x,point.y]]);await touch('touchMove',[[0,point.x+60,point.y+15]]);await touch('touchEnd',[]);await wait(50);assert(Math.abs(await value('planetariumState.view.ra')-initial)>.01,'Arraste nao navegou');assert.equal(await value('window.__lookCalls'),0,'Arraste recentralizou camera artificialmente');
 const fov=await value('planetariumState.view.fov');
 await touch('touchStart',[[0,point.x-40,point.y],[1,point.x+40,point.y]]);await touch('touchMove',[[0,point.x-80,point.y],[1,point.x+80,point.y]]);await touch('touchEnd',[]);await wait(50);const close=await value('planetariumState.view.fov');assert(close<fov*.8,'Pinca nao aproximou');
 await touch('touchStart',[[0,point.x-80,point.y],[1,point.x+80,point.y]]);await touch('touchMove',[[0,point.x-40,point.y],[1,point.x+40,point.y]]);await touch('touchEnd',[]);await wait(50);assert(await value('planetariumState.view.fov')>close*1.5,'Pinca nao afastou');
 assert.equal(await value('rotation.desiredAngle'),0,'Zoom girou campo');
 // Recolher objeto para alcançar a borda e ativar a rotação só por toque explícito.
 await value("document.querySelector('#sky-object-close').click();document.querySelector('#sky-center').click()");await wait(100);
 const edge=await value("(()=>{const f=document.querySelector('#fov-frame'),r=document.querySelector('#stage').getBoundingClientRect(),a=parseFloat(f.style.getPropertyValue('--angle'))*Math.PI/180,w=parseFloat(f.style.width)/2,h=parseFloat(f.style.height)/2,cx=r.left+r.width/2,cy=r.top+r.height/2;return [[w,0],[-w,0],[0,h],[0,-h]].map(([x,y])=>({x:cx+x*Math.cos(a)-y*Math.sin(a),y:cy+x*Math.sin(a)+y*Math.cos(a)})).find(p=>p.y>130&&p.y<370&&document.elementFromPoint(p.x,p.y)?.id==='planetarium-canvas')})()");assert(edge,'Borda acessivel nao encontrada');
 await touch('touchStart',[[0,edge.x,edge.y]]);await touch('touchEnd',[]);await wait(100);assert(await value("document.querySelector('#stage').classList.contains('framing-editing')"),'Toque na borda nao abriu rotacao');
 const width=await value("document.querySelector('#fov-frame').getBoundingClientRect().width");
 await value("document.querySelector('#focal-length').value=200;document.querySelector('#focal-length').dispatchEvent(new Event('change'))");
 assert(await value("document.querySelector('#fov-frame').getBoundingClientRect().width")<width*.3,'Focal nao reduziu campo');
 await touch('touchStart',[[0,400,150],[1,500,150]]);await touch('touchMove',[[0,400,125],[1,500,175]]);await touch('touchEnd',[]);await wait(50);
 assert(await value('rotation.desiredAngle')>20,'Dois dedos nao giraram o campo');assert.equal(await value('rotation.reportedAngle'),0,'Gesto confirmou rotacao sem autorizacao');
 await value("document.querySelector('#sky-navigate').click()");assert.equal(await value(`document.elementFromPoint(${point.x},${point.y}).id`),'planetarium-canvas');
 // Mosaico apenas planeja; dados esfericos e controles nao alteram alvo/apontamento.
 const selectedBefore=await value('JSON.stringify(targetSession.selected)'),pointedBefore=await value('JSON.stringify(targetSession.pointed)');
 await value("document.querySelector('#mosaic-button').click();document.querySelector('#mosaic-columns').value=3;document.querySelector('#mosaic-rows').value=2;document.querySelector('#mosaic-angle').value=15;document.querySelector('#mosaic-form').requestSubmit()");await wait(150);
 assert.equal(await value('mosaicState.plan.panels.length'),6);assert.equal(await value("document.querySelector('#mosaic-list').children.length"),6);assert(await value("document.querySelector('#stage').classList.contains('mosaic-visible')"));
 await value("document.querySelector('#mosaic-list button:last-child').click()");assert.equal(await value('mosaicState.selected'),6);assert.equal(await value('JSON.stringify(targetSession.selected)'),selectedBefore);assert.equal(await value('JSON.stringify(targetSession.pointed)'),pointedBefore);
 await value("window.__oldURL=URL.createObjectURL;URL.createObjectURL=b=>{window.__mosaicBlob=b;return window.__oldURL(b)};window.__oldClick=HTMLAnchorElement.prototype.click;HTMLAnchorElement.prototype.click=function(){window.__downloadName=this.download};document.querySelector('#mosaic-export').click();HTMLAnchorElement.prototype.click=window.__oldClick");
 assert.equal(await value('(async()=>JSON.parse(await window.__mosaicBlob.text()).panels.length)()'),6);assert.equal(await value('window.__downloadName'),'astroberry-mosaico-rascunho.json');
 await value("document.querySelector('#mosaic-show').click()");await wait(100);const anchorBefore=await value('JSON.stringify(mosaicState.plan.anchor)');
 await value("previewSkyObject(atlasCatalog.get(targetSession.selected.id))");assert.equal(await value("getComputedStyle(document.querySelector('#sky-object')).visibility"),'visible','Grade escondeu informacoes do objeto');await value("document.querySelector('#sky-object-close').click()");
 await touch('touchStart',[[0,450,170]]);await touch('touchMove',[[0,480,180]]);await touch('touchEnd',[]);assert.equal(await value('JSON.stringify(mosaicState.plan.anchor)'),anchorBefore,'Navegar alterou plano');
 await value('fitMosaic()');await wait(100);let shot=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(__dirname,'../docs/stellarium-mosaic-qa.png'),Buffer.from(shot.data,'base64'));
 // Dados fotometricos e imagens reais sao carregados localmente.
 await value("centerPlanetariumTarget(atlasCatalog.resolve('M42'));planetariumState.view.fitField(F.fieldOfView(state.focal,state.camera).width,state.camera.width/state.camera.height);requestSkyDraw()");
 for(let i=0;i<100&&!requests.some(u=>u.includes('/surveys/dss/Norder3/'));i++)await wait(100);
 assert(requests.some(u=>u.includes('/stars-deep/Norder')),'Catalogo profundo nao carregou');
 assert(requests.some(u=>u.includes('/surveys/dss/Norder3/')),'Imagens DSS nao carregaram');
 let faint=[];for(let i=0;i<60&&!faint.length;i++){faint=await value("(()=>{const m=stellariumState.renderer.module,found=[],samples=[],info=m.cwrap('obj_get_info_json','number',['number','number','string']);const cb=m.addFunction((user,obj)=>{const ptr=info(obj,m.observer.v,'vmag');if(ptr){const raw=JSON.parse(m.UTF8ToString(ptr)),n=raw?.swe_?raw.v:raw;m._free(ptr);if(samples.length<8)samples.push(n);if(typeof n==='number'&&n>7.1)found.push(n);}return found.length>=3?1:0;},'iii');try{m._module_list_objs2(m.core.stars.v,m.observer.v,8.5,0,cb);}finally{m.removeFunction(cb);}window.__starSamples=samples;return found})()");if(!faint.length)await wait(100);}
 if(!faint.length)console.log('RAW STAR SAMPLES',await value('window.__starSamples'),consoleMessages.slice(-5));
 assert(faint.length>0,'Nenhuma estrela alem de magnitude 7 no motor');
 console.log('Estrelas nativas mais fracas:',faint);
 await wait(600);const dssShot=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(__dirname,'../docs/stellarium-dss-qa.png'),Buffer.from(dssShot.data,'base64'));await value('fitMosaic()');
 // Posicionamento explicito: campo e grade, cancelamento e GoTo livre.
 const planOriginal=await value('JSON.stringify(mosaicState.plan)'),pointedOriginal=await value('JSON.stringify(targetSession.pointed)');
 await value("beginPlanning('mosaic')");await touch('touchStart',[[0,420,220]]);await touch('touchMove',[[0,470,240]]);await touch('touchEnd',[]);
 assert.notEqual(await value('JSON.stringify(mosaicState.plan)'),planOriginal,'Arraste nao moveu grade');assert.equal(await value('JSON.stringify(targetSession.pointed)'),pointedOriginal,'Arraste acionou GoTo');
 await value('finishPlanning(false)');assert.equal(await value('JSON.stringify(mosaicState.plan)'),planOriginal,'Cancelar nao restaurou grade');
 await value("beginPlanning('mosaic')");await touch('touchStart',[[0,400,200],[1,500,200]]);await touch('touchMove',[[0,410,180],[1,510,240]]);await touch('touchEnd',[]);
 assert(Math.abs(await value('mosaicState.plan.angle')-15)>5,'Rotacao global nao aplicada');assert.equal(await value('mosaicState.plan.panels.length'),6);assert.equal(await value('mosaicState.plan.overlap'),20);await value('finishPlanning(true)');
 await value("beginPlanning('field')");const fieldStart=await value('JSON.stringify(planningState.field)');await touch('touchStart',[[0,450,220]]);await touch('touchMove',[[0,500,245]]);await touch('touchEnd',[]);
 assert.notEqual(await value('JSON.stringify(planningState.field)'),fieldStart,'Campo nao foi arrastado');assert.equal(await value('JSON.stringify(targetSession.pointed)'),pointedOriginal);
 const destination=await value('({...planningState.field})');await value('finishPlanning(true)');await value("document.querySelector('#sky-plan-goto').click()");await wait(700);
 const arrived=await value('({...targetSession.pointed})');assert(Math.abs(arrived.ra-destination.ra)<1e-8&&Math.abs(arrived.dec-destination.dec)<1e-8,'GoTo nao usou regiao livre');assert.equal(await value('planningState.field'),null);
 const screenAngle=await value('displayFieldAngle()');await touch('touchStart',[[0,450,220]]);await touch('touchMove',[[0,500,245]]);await touch('touchEnd',[]);assert.equal(await value('displayFieldAngle()'),screenAngle,'Navegar girou campo');
 assert((await value("document.querySelector('#fov-caption').textContent")).includes('200 mm'),'Rotulo nao usa focal da sessao');
 await value("document.querySelector('#mosaic-edit').click();applyProfile({...activeProfile,focalLength:300})");assert(await value('mosaicStale()'),'Mudanca de focal nao invalidou rascunho');
 await value("document.querySelector('#desktop-button').click()");assert(!await value("document.querySelector('#utility-panel').classList.contains('mosaic-panel')"),'Painel mosaico vazou no desktop');
 assert(await value("document.querySelector('#desktop-open').href.startsWith('http')"));await value("document.querySelector('#desktop-url').value='javascript:alert(1)';document.querySelector('#desktop-url').dispatchEvent(new Event('input'))");assert(!await value("document.querySelector('#desktop-open').hasAttribute('href')"));
 await value("document.querySelector('#utility-close').click();document.querySelector('#mosaic-hide').click()");
 await value("document.querySelector('#sky-sensors').click();document.querySelector('#sensor-start').click()");await wait(50);
 if(await value('window.isSecureContext')){
  assert(await value('skySensors.enabled'),'Sensores nao ativaram em contexto seguro');
  const beforePointing=await value('JSON.stringify(targetSession.pointed)');await value("window.dispatchEvent(new DeviceOrientationEvent('deviceorientation',{alpha:0,beta:90,gamma:0}))");await wait(100);const beforePose=await value('stellariumState.renderer.getPose().direction');
  await value("window.dispatchEvent(new DeviceOrientationEvent('deviceorientation',{alpha:25,beta:90,gamma:0}))");await wait(100);const afterPose=await value('stellariumState.renderer.getPose().direction');assert(Math.hypot(...afterPose.map((x,i)=>x-beforePose[i]))>.1,'Orientacao nao movimentou ceu');assert.equal(await value('JSON.stringify(targetSession.pointed)'),beforePointing,'Sensor alterou apontamento');
  await value("document.querySelector('#sensor-start').click()");assert(!await value('skySensors.enabled'));
 }else{assert(!await value('skySensors.enabled'));assert(await value("document.querySelector('#sensor-status').textContent.includes('HTTPS')"),'HTTP sem aviso de contexto seguro');}
 await value("document.querySelector('#utility-close').click()");
 if(process.env.ASTROBERRY_EXPECT_GAIA==='1'){
  if(process.env.ASTROBERRY_TEST_GAIA_REGION==='1')await value("(()=>{const r=stellariumState.renderer;r.module.core.stars.addDataSource({url:new URL('vendor/stellarium/skydata/gaia16',document.baseURI).href,key:'gaia'});r.gaiaAvailable=true;planetariumState.deepStars=true;requestSkyDraw()})()");
  assert(await value('stellariumState.renderer.gaiaAvailable'),'Pacote Gaia nao habilitou');
  const ref=JSON.parse(fs.readFileSync(path.join(__dirname,'data/gaia16-reference.json'),'utf8'));
  await value(`stellariumState.renderer.module.core.time_speed=0;planetariumState.view.setCenter(${ref.ra},${ref.dec});stellariumState.renderer.setHorizontalFov(planetariumState.view,.05);planetariumState.view.readNative();requestSkyDraw()`);
  let picked=null;for(let i=0;i<100;i++){picked=await value("(()=>{const v=planetariumState.view;return stellariumState.renderer.pick(v.width/2,v.height/2)})()");if(picked?.aliases?.some(n=>n.includes(ref.id)))break;await wait(100);}
  if(!picked?.aliases?.some(n=>n.includes(ref.id))){console.log('GAIA DIAGNOSTIC',picked,await value('({fov:planetariumState.view.fov,mag:stellariumState.renderer.module.core.display_limit_mag,progress:stellariumState.renderer.module.core.progressbars,center:[planetariumState.view.ra,planetariumState.view.dec]})'),requests.filter(u=>u.includes('/gaia16/')).slice(-25),consoleMessages.slice(-10));const image=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(__dirname,'../docs/gaia16-debug.png'),Buffer.from(image.data,'base64'));}
  assert(picked?.aliases?.some(n=>n.includes(ref.id)),'Estrela Gaia real proxima de magnitude 16 nao foi selecionada');
  assert(Math.abs(picked.magnitude-ref.v)<.01,'Fotometria nativa divergente do dado original');
  assert(requests.some(u=>u.includes('/gaia16/Norder')),'Nenhum tile Gaia local carregado');
  console.log('PASS Gaia local real:',ref.id,'G',ref.g,'magnitude motor',picked.magnitude);
 }
 assert.equal(errors.length,0,errors.join('\n'));assert(!requests.some(u=>/^https?:/.test(u)&&!u.startsWith(previewOrigin+'/')),'Recurso externo solicitado');
 for(const [x,y] of [[450,180],[350,240],[650,200]]){const q=await value(`(()=>{const c=planetariumState.view.unproject(${x},${y});return planetariumState.view.project(c.ra,c.dec)})()`);assert(Math.hypot(q.x-x,q.y-y)<.01,'Projecao nativa nao e reversivel');}
 console.log('STELLARIUM',await value('stellariumState.renderer.frames'),'frames, projecao nativa e uso inteiramente local');
 const image=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(__dirname,'../docs/stellarium-touch-qa.png'),Buffer.from(image.data,'base64'));
 await value("document.querySelector('#stellarium-canvas').dispatchEvent(new Event('webglcontextlost',{cancelable:true}))");await wait(100);assert(await value('stellariumState.failed&&!stellariumState.active'),'Perda de WebGL nao ativou contingencia');assert(await value("document.querySelector('#stellarium-canvas').hidden"));
 console.log('PASS: Edge toque: arraste/pinca/rotacao/bateria, mosaico 2x3, lista, exportacao, perfil alterado e acesso Desktop sem conexao automatica; sem rede externa');
}finally{if(ws&&ws.readyState===1){try{await send('Browser.close');}catch{}ws.close();}else proc.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});

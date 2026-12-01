/* Céu de catálogo em tela cheia. Gestos de navegação e seleção não comandam hardware. */
'use strict';
const planetariumState={active:false,view:new AstroPlanetarium.SkyView(),preview:null,lines:true,names:true,milkyWay:true,grid:false,art:false,bounds:false,atmosphere:false,landscape:false,dss:true,points:new Map(),frame:null,hitObjects:[],photoField:false,lastSelected:null};
// Persist only visual layer switches; never observer coordinates or live state.
const skyLayerKeys=['lines','names','milkyWay','grid','art','bounds','atmosphere','landscape','dss'];
const skyLayerStorageKey='astroberry.sky.layers.v1';
try{
 const saved=JSON.parse(localStorage.getItem(skyLayerStorageKey));
 if(saved&&typeof saved==='object'&&!Array.isArray(saved))for(const key of skyLayerKeys)if(typeof saved[key]==='boolean')planetariumState[key]=saved[key];
}catch{} // Storage unavailable/corrupt: keep the normal visual defaults.
function saveSkyLayers(){
 try{localStorage.setItem(skyLayerStorageKey,JSON.stringify(Object.fromEntries(skyLayerKeys.map(key=>[key,planetariumState[key]]))));}catch{}
}
const skyStars=AstroSkyData.stars.map(s=>({id:s[0],v:AstroPlanetarium.vector(s[1],s[2]),mag:s[3],color:s[4]<.2?'#bfd8ff':s[4]>1?'#ffd3a2':'#f1f3ff'}));
const skyObjects=atlasCatalog.records.filter(r=>r.type!=='star').map(r=>({record:r,v:AstroPlanetarium.vector(r.ra,r.dec)}));
const skyLabels=AstroSkyData.constellations.map(r=>({...r,v:AstroPlanetarium.vector(r.ra,r.dec)}));
function planetariumFrameSize(){const field=F.fieldOfView(state.focal,state.camera);return planetariumState.view.frameSize(field.width,state.camera.width/state.camera.height);}
function showPlanetarium(record){
 if(typeof stopSkySensors==='function'&&skySensors.enabled)stopSkySensors('Vista centralizada pelo usuário.');
 if(!planetariumState.active){
  planetariumState.photoNote=$('#sensor-note').textContent;planetariumState.photoCaption=$('#fov-caption').textContent;$('#sensor-note').textContent='Campo angular calculado pelo sensor e distância focal do perfil. Céu equatorial de catálogo; sem apontamento real.';planetariumState.photoField=!$('#fov-frame').hidden;planetariumState.active=true;
  $('#stage').classList.add('planetarium-mode');$('#planetarium-canvas').hidden=false;$('#sky-toolbar').hidden=false;$('#sky-readout').hidden=false;
  $('#image-source').textContent='Planetário · catálogo local';$('#demo-label').hidden=true;
  $('#histogram-button').disabled=true;$('#solve-button').disabled=false;
  state.framing=true;$('#fov-frame').hidden=false;$('#stage').classList.add('framing-active');
 }
 $('#utility-panel').hidden=true;hideMount();closeFraming();
 const target=record||targetSession.selected||atlasCatalog.resolve('M42');
 if(target){planetariumState.preview=atlasCatalog.get(target.id)||target;planetariumState.view.setCenter(target.ra,target.dec);}
 resizePlanetarium();renderSkyObject();if(typeof startStellarium==='function'){startStellarium();if(stellariumState.active)$('#stellarium-canvas').hidden=false;}requestSkyDraw();
}
function leavePlanetarium(){
 if(typeof planningState!=='undefined'&&planningState.mode)finishPlanning(false);
 if(!planetariumState.active)return;
 if(typeof stopSkySensors==='function')stopSkySensors('Desativado ao sair do planetário.');planetariumState.active=false;$('#stellarium-canvas').hidden=true;clearSkyPointers();closeFraming();
 $('#stage').classList.remove('planetarium-mode');$('#planetarium-canvas').hidden=true;$('#sky-toolbar').hidden=true;$('#sky-readout').hidden=true;$('#sky-object').hidden=true;$('#sky-search-results').hidden=true;
 $('#image-source').textContent='Via Láctea · JPEG local';$('#demo-label').hidden=false;$('#histogram-button').disabled=false;$('#solve-button').disabled=false;
 $('#fov-caption').textContent='CAMPO · '+state.focal.toLocaleString('pt-BR')+' mm';$('#sensor-note').textContent=planetariumState.photoNote;
 $('#fov-frame').hidden=!planetariumState.photoField;state.framing=planetariumState.photoField;
 if(!state.framing)$('#stage').classList.remove('framing-active');if(typeof mosaicVisibility==='function')mosaicVisibility();positionImage();
}
function centerPlanetariumTarget(target=planetariumState.preview||targetSession.selected){
 if(typeof stopSkySensors==='function'&&skySensors.enabled)stopSkySensors('Vista centralizada pelo usuário.');
 if(!target)return;planetariumState.preview=atlasCatalog.get(target.id)||target;planetariumState.view.setCenter(target.ra,target.dec);renderSkyObject();requestSkyDraw();
}
function updatePlanetariumTarget(){
 if(!planetariumState.active)return;
 if(targetSession.selected?.id!==planetariumState.lastSelected){planetariumState.lastSelected=targetSession.selected?.id;if(targetSession.selected)planetariumState.preview=atlasCatalog.get(targetSession.selected.id);}
 renderSkyObject();requestSkyDraw();
}
function resizePlanetarium(){
 if(!planetariumState.active)return;
 const canvas=$('#planetarium-canvas'),stage=$('#stage'),ratio=typeof stellariumState!=='undefined'&&stellariumState.active?stellariumState.renderer.scale(stage.clientWidth,stage.clientHeight):AstroStellarium.renderScale(stage.clientWidth,stage.clientHeight,window.devicePixelRatio);
 canvas.width=Math.max(1,Math.round(stage.clientWidth*ratio));canvas.height=Math.max(1,Math.round(stage.clientHeight*ratio));
 planetariumState.pixelRatio=ratio;planetariumState.view.resize(stage.clientWidth,stage.clientHeight);
 positionImage();requestSkyDraw();
}
function requestSkyDraw(){
 if(!planetariumState.active||planetariumState.frame!==null)return;
 planetariumState.frame=requestAnimationFrame(()=>{planetariumState.frame=null;drawPlanetarium();});
}
function drawPlanetarium(){
 if(!planetariumState.active)return;
 const canvas=$('#planetarium-canvas'),ctx=canvas.getContext('2d'),view=planetariumState.view,W=view.width,H=view.height;
 ctx.setTransform(planetariumState.pixelRatio,0,0,planetariumState.pixelRatio,0,0);
 if(typeof stellariumState!=='undefined'&&stellariumState.active){
  const now=performance.now();if(now-stellariumState.lastFrame<33){requestSkyDraw();return;}stellariumState.lastFrame=now;
  try{ctx.clearRect(0,0,W,H);stellariumState.renderer.render(view,planetariumState);drawStellariumOverlay(ctx,view);requestSkyDraw();}catch(error){stellariumFallback(error);}return;
 }
 const bg=ctx.createRadialGradient(W*.5,H*.45,0,W*.5,H*.5,W*.7);bg.addColorStop(0,'#0b1527');bg.addColorStop(1,'#010309');ctx.fillStyle=bg;ctx.fillRect(0,0,W,H);
 // D3 cuida do recorte esférico das geometrias; espelhar AR preserva leste à esquerda.
 const projection=d3.geo.gnomonic().rotate([-view.ra*15,-view.dec,0]).scale(view.scale).translate([W/2,H/2]).clipAngle(88).clipExtent([[0,0],[W,H]]).precision(.7);
 const path=d3.geo.path().projection(projection).context(ctx);
 ctx.save();ctx.translate(W,0);ctx.scale(-1,1);
 if(planetariumState.milkyWay){ctx.globalAlpha=.14;ctx.fillStyle='#6f88b7';ctx.beginPath();path(AstroSkyData.milkyWay);ctx.fill();}
 if(planetariumState.grid){ctx.globalAlpha=.28;ctx.strokeStyle='#6f88ae';ctx.lineWidth=.6;ctx.beginPath();path(d3.geo.graticule().step([30,15])());ctx.stroke();}
 if(planetariumState.lines){ctx.globalAlpha=.4;ctx.strokeStyle='#6b81b5';ctx.lineWidth=.75;ctx.beginPath();path(AstroSkyData.lines);ctx.stroke();}
 ctx.restore();ctx.globalAlpha=1;
 const magnitudeLimit=Math.min(7,6.1+Math.max(0,Math.log2(75/view.fov))*.65),hits=[];
 for(const star of skyStars){
  if(star.mag>magnitudeLimit)continue;
  const p=view.projectVector(star.v);if(!p||p.x< -20||p.x>W+20||p.y< -20||p.y>H+20)continue;
  const radius=Math.max(.28,Math.min(4.8,1.2*Math.pow(10,-.15*(star.mag-2))*(.8+Math.sqrt(75/view.fov)*.2)));
  if(star.mag<2.3){const glow=ctx.createRadialGradient(p.x,p.y,0,p.x,p.y,radius*6);glow.addColorStop(0,star.color+'88');glow.addColorStop(.2,star.color+'30');glow.addColorStop(1,star.color+'00');ctx.fillStyle=glow;ctx.fillRect(p.x-radius*6,p.y-radius*6,radius*12,radius*12);}
  ctx.globalAlpha=Math.max(.3,Math.min(1,1-(star.mag-2)/9));ctx.fillStyle=star.color;ctx.beginPath();ctx.arc(p.x,p.y,radius,0,Math.PI*2);ctx.fill();ctx.globalAlpha=1;
  const named=atlasCatalog.get('HIP '+star.id);
  if(named){hits.push({record:named,x:p.x,y:p.y});if(planetariumState.names&&star.mag<2.1){ctx.fillStyle='#c8d6e6';ctx.font='10px Roboto,Arial';ctx.fillText(named.name,p.x+radius+5,p.y-4);}}
 }
 if(planetariumState.names){ctx.font='10px Roboto,Arial';ctx.textAlign='center';ctx.fillStyle='#7183a8';for(const c of skyLabels){const p=view.projectVector(c.v);if(p&&p.x>80&&p.x<W-80&&p.y>60&&p.y<H-30)ctx.fillText(c.name.toUpperCase(),p.x,p.y);}ctx.textAlign='left';}
 const dsoLimit=Math.min(14,7+Math.max(0,Math.log2(75/view.fov))*2);let labels=0;
 for(const object of skyObjects){
  const r=object.record;if((r.magnitude===null||r.magnitude>dsoLimit)&&r.id!==planetariumState.preview?.id)continue;
  const p=view.projectVector(object.v);if(!p||p.x< -10||p.x>W+10||p.y< -10||p.y>H+10)continue;
  ctx.strokeStyle=r.group==='galaxy'?'#d0a16c':r.group==='cluster'?'#bfc579':'#62b998';ctx.lineWidth=1;ctx.beginPath();
  if(r.group==='galaxy')ctx.ellipse(p.x,p.y,5,2.5,-.45,0,Math.PI*2);else if(r.group==='cluster')ctx.arc(p.x,p.y,4,0,Math.PI*2);else ctx.rect(p.x-3,p.y-3,6,6);ctx.stroke();
  hits.push({record:r,x:p.x,y:p.y});
  if(planetariumState.names&&labels<45&&(view.fov<25||(r.designation.startsWith('M ')&&r.magnitude<6))){ctx.fillStyle='#9cb6af';ctx.font='9px Roboto,Arial';ctx.fillText(r.designation,p.x+7,p.y+4);labels++;}
 }
 const preview=planetariumState.preview;
 if(preview){const p=view.project(preview.ra,preview.dec);if(p){ctx.strokeStyle='#55ee8a';ctx.lineWidth=1.4;ctx.beginPath();ctx.arc(p.x,p.y,10,0,Math.PI*2);ctx.moveTo(p.x-16,p.y);ctx.lineTo(p.x-7,p.y);ctx.moveTo(p.x+7,p.y);ctx.lineTo(p.x+16,p.y);ctx.moveTo(p.x,p.y-16);ctx.lineTo(p.x,p.y-7);ctx.moveTo(p.x,p.y+7);ctx.lineTo(p.x,p.y+16);ctx.stroke();}}
 planetariumState.hitObjects=hits;
 $('#sky-readout').textContent='VISTA '+view.fov.toFixed(1)+'° · AR '+AstroAtlas.formatRA(view.ra)+' · DEC '+AstroAtlas.formatDec(view.dec)+' · catálogo equatorial, sem horizonte';
 if(typeof drawMosaic==='function')drawMosaic(ctx,view);
 positionImage();
}
function renderSkyObject(){
 if(!planetariumState.active)return;
 const r=planetariumState.preview;$('#sky-object').hidden=!r;if(!r)return;
 const selected=targetSession.selected?.id===r.id,busy=targetSession.pending||bridge.sequence.active,pointed=targetSession.pointed?.id===r.id&&selected;
 $('#sky-object-name').textContent=r.designation+' · '+r.name;
 $('#sky-object-info').textContent=(AstroAtlas.TYPE_NAMES[r.type]||'Objeto de céu profundo')+' · mag '+(r.magnitude??'—');
 $('#sky-object-coordinates').textContent='AR '+AstroAtlas.formatRA(r.ra)+' · DEC '+AstroAtlas.formatDec(r.dec)+(r.frame?' · '+r.frame+' · '+r.source:'');
 $('#sky-use').disabled=busy;$('#sky-use').textContent=selected?'Selecionado':'Selecionar';
 $('#sky-goto').disabled=!selected||busy;$('#sky-goto').textContent=targetSession.pending?'Preparando…':'GoTo real';
 $('#sky-frame').disabled=!pointed||busy;
 $('#sky-operation').textContent=busy?(targetSession.pending?'GoTo, sem motor real.':'Captura em andamento; seleção bloqueada.'):pointed?'GoTo concluído. Pode enquadrar.':selected?'Alvo da sessão selecionado.':'Toque Selecionar para usar este alvo na sessão.';
}
function previewSkyObject(record,nativePicked=false){
 if(!nativePicked&&typeof stellariumState!=='undefined'&&stellariumState.active)stellariumState.renderer.highlight(record);
 planetariumState.preview=record;$('#sky-search-results').hidden=true;renderSkyObject();requestSkyDraw();
}
function skySearch(){
 const input=$('#sky-search'),list=$('#sky-search-results'),query=input.value.trim();list.replaceChildren();
 if(!query){list.hidden=true;return;}
 const result=atlasCatalog.search(query,'',7);if(typeof searchStellariumObject==='function'){const native=searchStellariumObject(query);if(native){result.records=result.records.filter(r=>r.id!==native.id&&AstroAtlas.normalize(r.designation)!==AstroAtlas.normalize(native.designation));result.records.unshift(native);}}list.hidden=false;
 for(const record of result.records){const b=document.createElement('button');b.type='button';b.textContent=record.designation+' · '+record.name;b.addEventListener('click',()=>{previewSkyObject(record);centerPlanetariumTarget(record);});list.append(b);}
 if(!result.records.length){const p=document.createElement('p');p.textContent='Nenhum alvo encontrado no catálogo local.';list.append(p);}
 if(typeof queryKStars==='function')queryKStars(query,record=>{
  if(!planetariumState.active||input.value.trim()!==query||list.hidden)return;
  const native=atlasCatalog.addTransient(record);
  for(const b of list.querySelectorAll('button'))if(AstroAtlas.normalize(b.textContent.split(' · ')[0])===AstroAtlas.normalize(native.designation))b.remove();
  if(!list.querySelector('button'))list.replaceChildren();
  const b=document.createElement('button');b.type='button';b.textContent=native.designation+' · '+native.name+' · KStars';
  b.addEventListener('click',()=>{previewSkyObject(native);centerPlanetariumTarget(native);});list.prepend(b);
 });
}
function openSkySettings(){
 // A imagem fotográfica tem resolução finita, distinta do catálogo de objetos.
 utility('Camadas do planetário','<p class="hint">Visualização nativa do Stellarium. Hora provisória do navegador; posição do Pi aguardando gpsd. O céu não é uma leitura da montagem.</p><label><input id="sky-lines-option" type="checkbox"> Linhas das constelações</label><label><input id="sky-names-option" type="checkbox"> Nomes e designações</label><label><input id="sky-mw-option" type="checkbox"> Via Láctea</label><label><input id="sky-grid-option" type="checkbox"> Grade equatorial</label><label><input id="sky-art-option" type="checkbox"> Figuras das constelações</label><label><input id="sky-bounds-option" type="checkbox"> Limites das constelações</label><label><input id="sky-atmosphere-option" type="checkbox"> Atmosfera</label><p class="hint" id="sky-depth-info"></p><label><input id="sky-dss-option" type="checkbox"> Imagens DSS locais</label><label><input id="sky-landscape-option" type="checkbox"> Horizonte e pontos cardeais</label><p class="hint">DSS offline: imagens detalhadas em 13 regiões, até cerca de 3,2 segundos de arco por pixel. Fora dessas áreas, base geral de cerca de 52 segundos de arco por pixel. Aproxime para ver os detalhes. Profundidade estelar conforme pacote local, zoom e brilho; G e V sao bandas diferentes. Arraste com um dedo e use pinça para aproximar ou afastar. Toque na borda do campo para editar a rotação com dois dedos; Navegar sai da edição.</p>',()=>{
  for(const [id,key] of [['#sky-lines-option','lines'],['#sky-names-option','names'],['#sky-mw-option','milkyWay'],['#sky-grid-option','grid'],['#sky-art-option','art'],['#sky-bounds-option','bounds'],['#sky-atmosphere-option','atmosphere'],['#sky-landscape-option','landscape'],['#sky-dss-option','dss']]){$(id).checked=planetariumState[key];$(id).addEventListener('change',e=>{planetariumState[key]=e.target.checked;saveSkyLayers();requestSkyDraw();});}
  const native=typeof stellariumState!=='undefined'&&stellariumState.active,available=native&&stellariumState.renderer.gaiaAvailable;$('#sky-depth-info').textContent=available?'Catálogo Gaia G ≤ 16 disponível offline. Magnitudes V quando fornecidas; caso contrário, G.':native?'Base até magnitude 12. Gaia não disponível neste servidor.':'Visualização de contingência: estrelas até magnitude 7.';
 });
}
const skyCanvas=$('#planetarium-canvas');let skyGesture=null,lastSkyTap=null;
function clearSkyPointers(){if(typeof stellariumState!=='undefined'&&stellariumState.active&&planetariumState.points.size)stellariumState.renderer.cancelPointers(planetariumState.points);const ids=[...planetariumState.points.keys()];planetariumState.points.clear();skyGesture=null;for(const id of ids)if(skyCanvas.hasPointerCapture(id))skyCanvas.releasePointerCapture(id);}
function tapSkyFieldBorder(point){
 if(typeof mosaicState!=='undefined'&&mosaicState.visible)return false;
 const view=planetariumState.view,size=planetariumFrameSize(),a=-displayFieldAngle()*Math.PI/180,dx=point.x-view.width/2,dy=point.y-view.height/2;
 if(typeof planningState!=='undefined'&&planningState.field)return false;
 const x=Math.abs(dx*Math.cos(a)-dy*Math.sin(a)),y=Math.abs(dx*Math.sin(a)+dy*Math.cos(a));
 return x<=size.width/2+12&&y<=size.height/2+12&&(Math.abs(x-size.width/2)<=12||Math.abs(y-size.height/2)<=12);
}
function canvasPoint(event){const r=skyCanvas.getBoundingClientRect();return {x:event.clientX-r.left,y:event.clientY-r.top};}
skyCanvas.addEventListener('pointerdown',event=>{
 if(event.button!==0||planetariumState.points.size>=2)return;event.preventDefault();
 const p=canvasPoint(event);if(typeof stopSkySensors==='function'&&skySensors.enabled)stopSkySensors('Controle por toque; sensores desativados.');planetariumState.points.set(event.pointerId,p);skyCanvas.setPointerCapture(event.pointerId);if(typeof stellariumState!=='undefined'&&stellariumState.active)stellariumState.renderer.pointer(event.pointerId,1,p.x,p.y);
 if(planetariumState.points.size===1)skyGesture={x:p.x,y:p.y,travel:0,multi:false};
 else{const [a,b]=planetariumState.points.values();skyGesture.multi=true;skyGesture.distance=Math.hypot(a.x-b.x,a.y-b.y);skyGesture.cx=(a.x+b.x)/2;skyGesture.cy=(a.y+b.y)/2;}
});
skyCanvas.addEventListener('pointermove',event=>{
 const old=planetariumState.points.get(event.pointerId);if(!old||!skyGesture)return;event.preventDefault();const p=canvasPoint(event);planetariumState.points.set(event.pointerId,p);
 if(typeof stellariumState!=='undefined'&&stellariumState.active){stellariumState.renderer.pointer(event.pointerId,-1,p.x,p.y);skyGesture.travel+=Math.hypot(p.x-old.x,p.y-old.y);}
 else if(planetariumState.points.size===1&&!skyGesture.multi){planetariumState.view.pan(p.x-old.x,p.y-old.y);skyGesture.travel+=Math.hypot(p.x-old.x,p.y-old.y);}
 else if(planetariumState.points.size===2){const [a,b]=planetariumState.points.values(),distance=Math.hypot(a.x-b.x,a.y-b.y),cx=(a.x+b.x)/2,cy=(a.y+b.y)/2;if(distance>12&&skyGesture.distance>12)planetariumState.view.zoom(skyGesture.distance/distance);planetariumState.view.pan(cx-skyGesture.cx,cy-skyGesture.cy);skyGesture.distance=distance;skyGesture.cx=cx;skyGesture.cy=cy;}
 requestSkyDraw();
});
skyCanvas.addEventListener('pointerup',event=>{
 if(!planetariumState.points.has(event.pointerId))return;const p=canvasPoint(event),gesture=skyGesture;
 if(typeof stellariumState!=='undefined'&&stellariumState.active)stellariumState.renderer.pointer(event.pointerId,0,p.x,p.y);planetariumState.points.delete(event.pointerId);if(skyCanvas.hasPointerCapture(event.pointerId))skyCanvas.releasePointerCapture(event.pointerId);
 if(!planetariumState.points.size){skyGesture=null;if(gesture&&!gesture.multi&&gesture.travel<7){
  if(lastSkyTap&&event.timeStamp-lastSkyTap.time<300&&Math.hypot(p.x-lastSkyTap.x,p.y-lastSkyTap.y)<20){if(typeof stellariumState!=='undefined'&&stellariumState.active)stellariumState.renderer.zoomAt(.6,p.x,p.y);else planetariumState.view.zoom(.6);lastSkyTap=null;requestSkyDraw();}
  else{lastSkyTap={...p,time:event.timeStamp};if(tapSkyFieldBorder(p)){clearSkyPointers();openFraming(true);requestSkyDraw();return;}if(typeof pickStellariumObject==='function'&&pickStellariumObject(p,true))return;let best=null,dist=24;for(const hit of planetariumState.hitObjects){const d=Math.hypot(hit.x-p.x,hit.y-p.y);if(d<dist){best=hit.record;dist=d;}}if(best)previewSkyObject(best);else{$('#sky-object').hidden=true;planetariumState.preview=null;requestSkyDraw();}}
 }}
});
skyCanvas.addEventListener('pointercancel',clearSkyPointers);
skyCanvas.addEventListener('lostpointercapture',event=>{if(planetariumState.points.has(event.pointerId))clearSkyPointers();});
skyCanvas.addEventListener('wheel',event=>{event.preventDefault();const factor=Math.exp(Math.max(-200,Math.min(200,event.deltaY))*.002),p=canvasPoint(event);if(typeof stellariumState!=='undefined'&&stellariumState.active)stellariumState.renderer.zoomAt(factor,p.x,p.y);else planetariumState.view.zoom(factor);requestSkyDraw();},{passive:false});
skyCanvas.addEventListener('keydown',event=>{const steps={ArrowLeft:[30,0],ArrowRight:[-30,0],ArrowUp:[0,30],ArrowDown:[0,-30]};if(steps[event.key]){event.preventDefault();planetariumState.view.pan(...steps[event.key]);requestSkyDraw();}else if(['+','=','-'].includes(event.key)){event.preventDefault();planetariumState.view.zoom(event.key==='-'?1.4:1/1.4);requestSkyDraw();}});
$('#sky-search').addEventListener('input',skySearch);
$('#sky-image').addEventListener('click',()=>{const p=cameraControl.data?.run?.latestImage;if(p)imagePreviewUI.show(p);else captureFilesUI.open();});
$('#sky-zoom-in').addEventListener('click',()=>{planetariumState.view.zoom(1/1.5);requestSkyDraw();});
$('#sky-zoom-out').addEventListener('click',()=>{planetariumState.view.zoom(1.5);requestSkyDraw();});
$('#sky-center').addEventListener('click',()=>{centerPlanetariumTarget();planetariumState.view.fitField(F.fieldOfView(state.focal,state.camera).width,state.camera.width/state.camera.height);requestSkyDraw();});
$('#sky-layers').addEventListener('click',openSkySettings);
$('#sky-catalog').addEventListener('click',()=>openAtlas($('#sky-search').value));
$('#sky-navigate').addEventListener('click',()=>{closeFraming();requestSkyDraw();});
$('#sky-object-close').addEventListener('click',()=>{planetariumState.preview=null;$('#sky-object').hidden=true;if(typeof stellariumState!=='undefined'&&stellariumState.active)stellariumState.renderer.module.core.selection=null;requestSkyDraw();});
$('#sky-object-center').addEventListener('click',()=>centerPlanetariumTarget());
$('#sky-use').addEventListener('click',()=>{if(planetariumState.preview)selectSessionTarget(planetariumState.preview.id);});
$('#sky-goto').addEventListener('click',()=>{if(planetariumState.preview)simulateTargetGoto(planetariumState.preview.id);});
$('#sky-frame').addEventListener('click',()=>{centerPlanetariumTarget();planetariumState.view.fitField(F.fieldOfView(state.focal,state.camera).width,state.camera.width/state.camera.height);openFraming();requestSkyDraw();});
window.addEventListener('resize',()=>{clearSkyPointers();resizePlanetarium();});

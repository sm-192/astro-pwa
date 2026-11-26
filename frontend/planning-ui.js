/* Planejamento local: gestos nunca acionam equipamentos. */
'use strict';
const planningState={mode:null,field:null,points:new Map(),gesture:null,snapshot:null,serial:0};
const normalizePlanAngle=a=>((a%360)+360)%360;
function planningBusy(){return rotation.pending||targetSession.pending||bridge.sequence.active;}
function northAt(view,c){const a=c.ra*Math.PI/12,d=c.dec*Math.PI/180,v=AstroPlanetarium.vector(c.ra,c.dec),n=[-Math.cos(a)*Math.sin(d),-Math.sin(a)*Math.sin(d),Math.cos(d)],p=view.project(c.ra,c.dec),q=view.projectVector(v.map((x,i)=>x+n[i]*1e-5));return p&&q?Math.atan2(q.x-p.x,p.y-q.y)*180/Math.PI:0;}
function planningCenter(){return planningState.field||{ra:planetariumState.view.ra,dec:planetariumState.view.dec};}
function positionPlannedField(){
 const el=$('#fov-frame');let c=null;
 if(planetariumState.active&&planningState.field)c=planetariumState.view.project(planningState.field.ra,planningState.field.dec);
 el.style.left=c?c.x+'px':'50%';el.style.top=c?c.y+'px':'50%';
 if(planningState.field&&planetariumState.active)el.style.visibility=c?'':'hidden';else el.style.visibility='';
}
function regeneratePlan(plan,center,angle){return AstroMosaic.createPlan({...plan,...center,label:'Região planejada',targetId:null,angle:normalizePlanAngle(angle)});}
function planningStatus(message){$('#planning-status').textContent=message;}
function beginPlanning(mode){
 if(!planetariumState.active||planningBusy()){toast('Abra o planetário e conclua operações pendentes.');return;}
 if(mode==='mosaic'&&(!mosaicState.plan||mosaicStale())){toast('Gere uma grade com o perfil atual primeiro.');return;}
 if(planningState.mode)finishPlanning(false);
 stopSkySensors('Pausado para posicionar o planejamento.');clearSkyPointers();closeFraming();$('#utility-panel').hidden=true;$('#sky-object').hidden=true;
 planningState.snapshot={field:planningState.field?{...planningState.field}:null,plan:mosaicState.plan,visible:mosaicState.visible,angle:rotation.desiredAngle};planningState.mode=mode;
 if(mode==='field'){mosaicState.visible=false;planningState.field={...planningCenter()};state.framing=true;$('#fov-frame').hidden=false;$('#stage').classList.add('framing-active');}
 $('#stage').classList.add('planning-editing');$('#planning-bar').hidden=false;
 planningStatus((mode==='field'?'Campo':'Grade')+': arraste com um dedo; gire com dois. Nenhum comando enviado.');requestSkyDraw();positionImage();
}
function releasePlanningPointers(){const ids=[...planningState.points.keys()];planningState.points.clear();planningState.gesture=null;for(const el of [skyCanvas,$('#image-plane')])for(const id of ids)if(el.hasPointerCapture(id))el.releasePointerCapture(id);}
function finishPlanning(commit){
 if(!planningState.mode)return;
 if(!commit){const s=planningState.snapshot;planningState.field=s.field;mosaicState.plan=s.plan;mosaicState.visible=s.visible;if(!rotation.pending)rotation.setDesired(s.angle);}
 else if(planningState.mode==='field'&&planningState.field){planningState.field={...planningState.field,screenAngle:rotation.desiredAngle,celestialAngle:normalizePlanAngle(rotation.desiredAngle-northAt(planetariumState.view,planningState.field)),focal:state.focal,profileId:activeProfile.id};}
 releasePlanningPointers();planningState.mode=null;planningState.snapshot=null;$('#stage').classList.remove('planning-editing');$('#planning-bar').hidden=true;refreshRotation();positionImage();requestSkyDraw();
}
function planningGestureStart(){
 const pts=[...planningState.points.values()],c=planningState.mode==='field'?planningCenter():mosaicState.plan.anchor,screen=planetariumState.view.project(c.ra,c.dec);
 if(!screen)return;const p=pts.reduce((s,p)=>({x:s.x+p.x/pts.length,y:s.y+p.y/pts.length}),{x:0,y:0});
 planningState.gesture={origin:p,screen,center:{...c},field:planningState.field?{...planningState.field}:null,plan:mosaicState.plan,rotation:rotation.desiredAngle,angle:pts.length===2?Math.atan2(pts[1].y-pts[0].y,pts[1].x-pts[0].x):null,lastAngle:pts.length===2?Math.atan2(pts[1].y-pts[0].y,pts[1].x-pts[0].x):null,north:northAt(planetariumState.view,c)};
}
function planningEvent(e){
 if(!planningState.mode)return;
 e.preventDefault();e.stopImmediatePropagation();
 if(planningBusy()){finishPlanning(false);return;}
 const el=e.currentTarget,r=$('#stage').getBoundingClientRect(),point={x:e.clientX-r.left,y:e.clientY-r.top};
 if(e.type==='pointerdown'){
  if(e.button!==0||planningState.points.size>=2)return;planningState.points.set(e.pointerId,point);el.setPointerCapture(e.pointerId);planningGestureStart();return;
 }
 if(!planningState.points.has(e.pointerId))return;
 if(e.type==='pointercancel'||e.type==='lostpointercapture'){
  const g=planningState.gesture;if(g){planningState.field=g.field;mosaicState.plan=g.plan;rotation.setDesired(g.rotation);}releasePlanningPointers();refreshRotation();positionImage();requestSkyDraw();return;
 }
 if(e.type==='pointerup'){planningState.points.delete(e.pointerId);if(el.hasPointerCapture(e.pointerId))el.releasePointerCapture(e.pointerId);planningState.gesture=null;if(planningState.points.size)planningGestureStart();return;}
 if(e.type!=='pointermove'||!planningState.gesture)return;
 planningState.points.set(e.pointerId,point);const g=planningState.gesture,pts=[...planningState.points.values()],mid=pts.reduce((s,p)=>({x:s.x+p.x/pts.length,y:s.y+p.y/pts.length}),{x:0,y:0});
 const center=planetariumState.view.unproject(g.screen.x+mid.x-g.origin.x,g.screen.y+mid.y-g.origin.y);
 if(!center||!Number.isFinite(center.ra)||!Number.isFinite(center.dec))return;
 let delta=0;if(pts.length===2&&g.angle!==null){const angle=Math.atan2(pts[1].y-pts[0].y,pts[1].x-pts[0].x);delta=(angle-(planningState.mode==='field'?g.lastAngle:g.angle))*180/Math.PI;delta=((delta+540)%360)-180;if(planningState.mode==='field')g.lastAngle=angle;}
 try{
  if(planningState.mode==='field'){planningState.field={ra:center.ra,dec:center.dec};rotation.setDesired(rotation.desiredAngle+delta);}
  else mosaicState.plan=regeneratePlan(g.plan,center,g.plan.angle+g.north+delta-northAt(planetariumState.view,center));
  planningStatus('AR '+AstroAtlas.formatRA(center.ra)+' · DEC '+AstroAtlas.formatDec(center.dec)+' · '+(planningState.mode==='field'?rotation.desiredAngle:mosaicState.plan.angle).toFixed(1)+'° · SIM');refreshRotation();positionImage();requestSkyDraw();
 }catch(error){planningStatus(error.message);}
}
async function gotoPlanned(center,label,after){
 if(planningBusy()){toast('Aguarde o fim da operação planejada.');return;}
 if(planningState.mode){toast('Confirme ou cancele o posicionamento antes do GoTo.');return;}
 const record=atlasCatalog.addTransient({id:'PLAN:'+ ++planningState.serial,designation:label,name:'Região livre planejada',ra:center.ra,dec:center.dec,type:'planned',magnitude:null,size:'',aliases:[]});
 if(await simulateTargetGoto(record.id)){after?.();positionImage();requestSkyDraw();}
}
function gotoPlannedMosaic(index){
 if(!mosaicState.plan||mosaicStale()){toast('Atualize a grade para o perfil atual.');return;}
 const p=index?mosaicState.plan.panels.find(p=>p.index===index):mosaicState.plan.anchor;if(!p)return;
 return gotoPlanned(p,index?'Mosaico P'+index:'Centro do mosaico');
}
const placeButton=document.createElement('button');placeButton.id='sky-place';placeButton.textContent='Posicionar';placeButton.addEventListener('click',()=>beginPlanning('field'));$('#sky-toolbar').append(placeButton);
const fieldGoto=document.createElement('button');fieldGoto.id='sky-plan-goto';fieldGoto.textContent='GoTo campo real';fieldGoto.addEventListener('click',()=>gotoPlanned(planningCenter(),'Campo planejado',()=>{planningState.field=null;}));$('#sky-toolbar').append(fieldGoto);
const planningBar=document.createElement('div');planningBar.id='planning-bar';planningBar.className='planning-bar glass';planningBar.hidden=true;
const status=document.createElement('span');status.id='planning-status';status.setAttribute('role','status');planningBar.append(status);
for(const [id,label,commit] of [['planning-confirm','Confirmar posição',true],['planning-cancel','Cancelar',false]]){const b=document.createElement('button');b.id=id;b.textContent=label;b.addEventListener('click',()=>finishPlanning(commit));planningBar.append(b);}
$('#stage').append(planningBar);
for(const el of [skyCanvas,$('#image-plane')])for(const name of ['pointerdown','pointermove','pointerup','pointercancel','lostpointercapture'])el.addEventListener(name,planningEvent,true);
skyCanvas.addEventListener('wheel',e=>{if(planningState.mode){e.preventDefault();e.stopImmediatePropagation();}},{capture:true,passive:false});
skyCanvas.addEventListener('keydown',e=>{if(planningState.mode){e.preventDefault();e.stopImmediatePropagation();if(e.key==='Escape')finishPlanning(false);}},{capture:true});
$('#mosaic-place').addEventListener('click',()=>beginPlanning('mosaic'));$('#mosaic-goto').addEventListener('click',()=>gotoPlannedMosaic());
for(const selector of ['#sky-image','#sky-navigate','#mosaic-hide','#framing-button','#rotator-button','#mosaic-button','#sky-center','#sky-frame','#sky-zoom-in','#sky-zoom-out','#sky-search','#atlas-button'])$(selector).addEventListener('click',()=>{if(planningState.mode)finishPlanning(false);},true);
window.addEventListener('resize',()=>{if(planningState.mode)finishPlanning(false);});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&planningState.mode)finishPlanning(false);});

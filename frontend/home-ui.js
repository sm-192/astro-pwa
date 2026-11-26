/* Planetarium home; floating controls never reserve canvas space. */
'use strict';
$('#field-gesture-toggle').addEventListener('click',()=>{
 const active=!$('#stage').classList.contains('field-gesture');
 if(gesture.points.size)endGesture(true);
 clearSkyPointers();$('#stage').classList.toggle('field-gesture',active);$('#field-gesture-toggle').setAttribute('aria-pressed',String(active));
});
$('#image-plane').addEventListener('wheel',event=>{
 if(!planetariumState.active||planningState.mode)return;
 event.preventDefault();const factor=Math.exp(Math.max(-200,Math.min(200,event.deltaY))*.002),p=canvasPoint(event);
 if(stellariumState.active)stellariumState.renderer.zoomAt(factor,p.x,p.y);else planetariumState.view.zoom(factor);requestSkyDraw();
},{passive:false});
$('#sky-image').textContent='Ultima foto';
const previousShowPlanetarium=showPlanetarium;
showPlanetarium=function(...args){
 globalThis.imagePreviewUI?.clear();
 if($('#stage').classList.contains('live-mode')){
  globalThis.liveViewUI?.clear();
  if(cameraControl.data?.live?.owned)cameraControl.command('live-stop').catch(()=>{});
 }
 return previousShowPlanetarium(...args);
};
document.addEventListener('DOMContentLoaded',()=>{
 showPlanetarium();document.body.classList.add('home-ready');planetariumState.preview=null;renderSkyObject();$('#histogram').hidden=true;setExpanded('#histogram-button',false);requestSkyDraw();
});

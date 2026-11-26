/* Real camera commands only; progress comes from Ekos snapshots. */
'use strict';
const sequence=bridge.sequence;
const seconds=value=>Number.isFinite(value)?value.toLocaleString('pt-BR',{maximumFractionDigits:1})+' s':'\u2014';
function startSequence(){globalThis.cameraControl?.shutter();}
function pauseOrResume(){globalThis.cameraControl?.shutter();}
function cancelSequence(){return globalThis.cameraControl?.command('abort');}
function renderSequence(){if(globalThis.cameraControl)cameraControl.render();else $('#shutter').disabled=true;}
function openCapturePanel(){globalThis.cameraControl?.open();}
$('#shutter').addEventListener('click',startSequence);
$('#capture-mode').addEventListener('click',()=>globalThis.liveViewUI?.activate());
$('#camera-config-button').addEventListener('click',openCapturePanel);
function positionSessionCounter(){
  const badge=$('#sequence-badge'),plane=$('#image-plane'),frame=$('#fov-frame');
  if(badge.hidden||!plane.clientWidth||!plane.clientHeight)return;
  const corner=F.fieldCorner(parseFloat(frame.style.width)||0,parseFloat(frame.style.height)||0,typeof displayFieldAngle==='function'?displayFieldAngle():rotation.desiredAngle);
  const x=Math.max(badge.offsetWidth+4,Math.min(plane.clientWidth-4,frame.offsetLeft+corner.x));
  const y=Math.max(badge.offsetHeight+4,Math.min(plane.clientHeight-4,frame.offsetTop+corner.y-4));
  badge.style.left=x+'px';badge.style.top=y+'px';
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden)globalThis.cameraControl?.refresh();});
renderSequence();

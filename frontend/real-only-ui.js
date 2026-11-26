/* Production startup: native reads only; enable/connect/capture always explicit. */
'use strict';
document.addEventListener('DOMContentLoaded',()=>{
 cameraControl.real=true;document.body.classList.add('camera-real');cameraControl.refresh();
 if(!cameraControl.timer)cameraControl.timer=setInterval(()=>cameraControl.refresh(),3000);
 mountControlUI.start();
 $('#rotation-confirm').disabled=true;$('#rotation-confirm').textContent='Rotacionador indisponível';
 $('#reported-readout').textContent='—';
 $('#demo-label').hidden=true;
});

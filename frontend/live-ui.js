/* Live CCD1 frames only. No simulated images or exposure-loop fallback. */
'use strict';
(function(){
 const camera=globalThis.cameraControl;
 const image=document.createElement('img');image.id='live-image';image.alt='Live View da câmera no Pi';image.hidden=true;$('#stage').append(image);
 const bar=document.createElement('div');bar.className='live-toolbar glass';bar.id='live-toolbar';bar.hidden=true;
 bar.innerHTML='<button id="live-sky">Planetário</button><span id="live-status" role="status">Aguardando câmera…</span><div id="live-zoom" role="group" aria-label="Ampliação eletrônica da câmera" hidden><button data-live-zoom="1">1×</button><button data-live-zoom="5">5×</button><button data-live-zoom="10">10×</button></div><button id="live-stop">Parar Live View</button>';
 $('#stage').append(bar);
 const alternate=document.createElement('button');alternate.textContent='Recuperar vídeo';bar.insertBefore(alternate,$('#live-stop'));
 const canvas=document.createElement('canvas');canvas.hidden=true;canvas.style.cssText='position:absolute;inset:0;width:100%;height:100%;object-fit:contain;background:#060606';$('#stage').append(canvas);
 canvas.id='live-frames';
 let fallback=false,opened=0,suspended=false;
 async function frames(id){
  let after=0,last=performance.now();
  while(id===epoch&&fallback&&!document.hidden&&camera.data?.live?.owned){
   try{
    const r=await fetch(new URL('bridge/camera/live/frame?after='+after,location.href),{cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(2500)});
    const next=Number(r.headers.get('X-Frame-Sequence'));
    if(r.status!==200||!Number.isSafeInteger(next)||next<=after)throw Error();
    const bitmap=await createImageBitmap(await r.blob());
    try{
     if(id!==epoch||!fallback||!camera.data?.live?.owned||document.hidden)return;
     if(canvas.width!==bitmap.width||canvas.height!==bitmap.height){canvas.width=bitmap.width;canvas.height=bitmap.height;}
     canvas.getContext('2d').drawImage(bitmap,0,0);
     after=next;last=performance.now();
     if(canvas.hidden){canvas.hidden=false;positionImage();}
     $('#live-status').textContent='LIVE · '+canvas.width+' × '+canvas.height+' · quadro '+after;
     $('#image-source').textContent='Live View · quadros JPEG';
    }finally{bitmap.close();}
   }catch{
    if(id!==epoch)return;
    if(performance.now()-last>3000){canvas.hidden=true;$('#live-status').textContent='Sem novos quadros';}
    await new Promise(resolve=>setTimeout(resolve,100));
   }
   await new Promise(resolve=>setTimeout(resolve,35));
  }
 }
 function recover(){
  if(document.hidden||suspended||fallback||!camera.data?.live?.owned||!$('#stage').classList.contains('live-mode'))return;
  fallback=true;clearInterval(timer);timer=null;image.hidden=true;image.removeAttribute('src');
  alternate.textContent='Vídeo contínuo';$('#live-status').textContent='Buscando quadros…';frames(++epoch);
 }
 alternate.onclick=()=>fallback?show():recover();
 let timer=null,loading=false,sequence=0,lastFrame=0,streamFailed=false,epoch=0,starting=false,stopping=null;
 function renderButton(){
  const live=camera.data?.live,active=live?.owned&&$('#stage').classList.contains('live-mode');
  const captureBusy=camera.data?.capabilities?.exposureBusy||camera.data?.run&&!['Complete','Idle','Aborted','Error'].includes(camera.data.run.state);
  const button=$('#capture-mode');button.textContent=active?'Parar Live':'Live View';
  button.setAttribute('aria-label',active?'Parar Live View':'Abrir Live View da câmera');button.setAttribute('aria-pressed',String(Boolean(active)));
  button.classList.toggle('selected',Boolean(active));button.disabled=Boolean(camera.busy||camera.data?.pendingCommand||captureBusy&&!live?.owned||live?.active&&!live?.owned||camera.data?.ready&&live?.supported===false);
  button.title=captureBusy&&!live?.owned?'Aguarde a captura terminar':camera.data?.ready&&live?.supported===false?'Live View não suportado pelo driver':'Live View da câmera';
  const modes=camera.data?.capabilities?.liveZoom||[];$('#live-zoom').hidden=!modes.length;
  for(const control of bar.querySelectorAll('[data-live-zoom]')){
   const zoom=Number(control.dataset.liveZoom);control.disabled=Boolean(camera.busy||!live?.owned||!modes.includes(zoom));
   control.setAttribute('aria-pressed',String(live?.zoom===zoom));control.classList.toggle('selected',live?.zoom===zoom);
   control.title=zoom===1?'Campo completo':'Ampliação eletrônica de uma região · não aumenta o campo completo';
  }
 }
 async function activate(){
  if(camera.busy||stopping)return;
  if(camera.data?.live?.owned){if($('#stage').classList.contains('live-mode'))await stop();else show();return;}
  if(camera.failure||!camera.data?.ready||!camera.data?.armed){camera.open();toast('Conecte e habilite a câmera para iniciar o Live View.','CÂMERA');return;}
  if(camera.data.live?.active&&!camera.data.live.owned){toast('O Live View foi iniciado por outro controlador. Confira e pare pelo Ekos.','CÂMERA');return;}
  if(!camera.data.live?.supported){toast('Este driver não informa suporte a Live View.','CÂMERA');return;}
  if(camera.data.capabilities?.exposureBusy||camera.data.run&&!['Complete','Idle','Aborted','Error'].includes(camera.data.run.state)){toast('Aguarde a captura terminar antes do Live View.','CÂMERA');return;}
  const requestedEpoch=epoch;starting=true;
  try{await camera.command('live-start');if(camera.data?.live?.owned&&requestedEpoch===epoch&&!document.hidden)show();}catch{}
  finally{starting=false;}
 }
 const cameraRender=camera.render.bind(camera),cameraOpen=camera.open.bind(camera);
 camera.render=function(){
  cameraRender();renderButton();if(!this.real)return;
  const live=this.data?.live;
  if(live?.active||live?.owned){$('#shutter').disabled=true;$('#real-camera-start')?.setAttribute('disabled','');$('#real-camera-sim')?.setAttribute('disabled','');}
  if($('#real-camera-live')){
   $('#real-camera-live').disabled=this.busy||this.failure||!this.data?.armed||!this.data.ready||!live?.supported||Boolean(live?.active&&!live?.owned)||Boolean(this.data.pendingCommand)||Boolean(this.data.capabilities?.exposureBusy&&!live?.owned)||Boolean(this.data.run&&!['Complete','Idle','Aborted','Error'].includes(this.data.run.state));
   $('#real-camera-live').textContent=live?.owned?'Abrir Live View':'Iniciar Live View';
   $('#real-live-note').textContent=live?.error==='live-expired'?'Live View encerrado por falta de atualização. Você pode iniciá-lo novamente.':live?.error?'Live View interrompido: '+live.error:live?.supported?'Streaming informado pelo driver. Sem gravar frames de vídeo em disco.':'Este driver ainda não informou suporte a Live View.';
   $('#real-live-off').hidden=!live?.owned;$('#real-live-off').disabled=this.busy;
  }
  if($('#stage').classList.contains('live-mode')&&!live?.owned){
   $('#live-status').textContent=this.failure?'Conexão perdida · aguardando estado':live?.error?'Live View interrompido. Confira a câmera.':'Live View parado';
   image.hidden=true;canvas.hidden=true;
  }
 };
 camera.open=function(){
  cameraOpen();
  if(!$('#real-camera-form'))return;
  const section=document.createElement('div');section.className='live-actions';
  section.innerHTML='<button id="real-camera-live" class="green">Iniciar Live View</button><button id="real-live-off" hidden>Parar Live View</button><p class="hint" id="real-live-note"></p>';
  $('#real-camera-form').before(section);
  $('#real-camera-live').onclick=()=>{if(camera.data?.live?.owned)show();else activate();};
  $('#real-live-off').onclick=()=>stop();camera.render();
 };
 // The browser decodes continuous MJPEG. This poll is telemetry only, once/s.
 async function poll(){
  if(loading||document.hidden||!$('#stage').classList.contains('live-mode')||!camera.data?.live?.owned)return;
  loading=true;const generation=epoch;
  const requestedAt=performance.now();
  try{
   const url=new URL('bridge/camera/live/status',location.href);
   if(url.origin!==location.origin||!url.pathname.startsWith('/pwa/bridge/'))throw Error();
   const response=await fetch(url,{cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(4000)});
   if(!response.ok)throw Error();const data=await response.json();
   if(generation!==epoch)return;
   if(!data.active||!Number.isInteger(data.sequence)||!Number.isFinite(data.frameAgeMs)||data.frameAgeMs<0||data.frameAgeMs+performance.now()-requestedAt>5000){
    if(performance.now()-lastFrame>5000){image.hidden=true;$('#live-status').textContent='Aguardando vídeo da câmera…';}return;
   }
   if(data.sequence!==sequence){sequence=data.sequence;lastFrame=performance.now();}
   if(streamFailed||!image.naturalWidth){if(performance.now()-opened>3000)recover();return;}
   image.hidden=false;positionImage();
   $('#live-status').textContent='LIVE · '+image.naturalWidth+' × '+image.naturalHeight+' · '+data.fps+' fps no Pi · frame '+sequence;
   $('#image-source').textContent='Live View · vídeo contínuo · câmera real · sem gravação';
  }catch{if(generation===epoch&&performance.now()-lastFrame>5000){image.hidden=true;$('#live-status').textContent='Sem vídeo confirmado · confira a conexão';}}
  finally{loading=false;}
 }
 image.onerror=()=>{
  if(suspended||fallback||!$('#stage').classList.contains('live-mode'))return;
  streamFailed=true;image.hidden=true;image.removeAttribute('src');
  recover();
 };
 function show(){
  fallback=false;canvas.hidden=true;opened=performance.now();alternate.textContent='Recuperar vídeo';
  globalThis.imagePreviewUI?.clear();
  leavePlanetarium();$('#stage').classList.add('live-mode');image.hidden=true;$('#demo-label').hidden=true;$('#image-source').textContent='Live View · aguardando câmera real';
  syncFrameVisibility();
  $('#utility-panel').hidden=true;bar.hidden=false;sequence=0;lastFrame=performance.now();epoch++;streamFailed=false;
  image.src=new URL('bridge/camera/live/stream',location.href).href;
  if(!timer)timer=setInterval(poll,1000);renderButton();poll();
 }
 function clear(){
  suspended=false;fallback=false;canvas.hidden=true;
  epoch++;clearInterval(timer);timer=null;bar.hidden=true;image.hidden=true;$('#stage').classList.remove('live-mode');
  syncFrameVisibility();
  image.removeAttribute('src');streamFailed=false;renderButton();
 }
 function stop(){
  if(stopping)return stopping;
  clear();showPlanetarium();
  stopping=(async()=>{
   while(camera.busy)await new Promise(resolve=>setTimeout(resolve,50));
   try{if(camera.data?.live?.owned)await camera.command('live-stop');}catch{}
  })().finally(()=>{stopping=null;renderButton();});
  return stopping;
 }
 $('#live-sky').onclick=()=>stop();$('#live-stop').onclick=()=>stop();
 for(const control of bar.querySelectorAll('[data-live-zoom]'))control.onclick=async()=>{
  if(camera.busy||!camera.data?.live?.owned)return;
  $('#live-status').textContent='Ajustando ampliação na câmera…';
  try{await camera.command('live-zoom',{zoom:Number(control.dataset.liveZoom)});}catch{}
 };
 document.addEventListener('visibilitychange',async()=>{
  if(document.hidden){
   if(starting){stop();return;}
   if(!$('#stage').classList.contains('live-mode')||!camera.data?.live?.owned)return;
   // Release this viewer. The Pi expires an unattended stream after 15 s.
   suspended=true;epoch++;clearInterval(timer);timer=null;
   image.hidden=true;canvas.hidden=true;image.removeAttribute('src');
   return;
  }
  if(!suspended)return;
  const generation=epoch;
  $('#live-status').textContent='Verificando vídeo…';
  while(camera.loading&&generation===epoch)await new Promise(resolve=>setTimeout(resolve,50));
  if(generation!==epoch||document.hidden)return;
  await camera.refresh();
  if(generation!==epoch||document.hidden)return;
  suspended=false;
  const live=camera.data?.live;
  if(camera.failure||!live?.active||!live.owned){
   clear();showPlanetarium();toast('Abra o Live View para retomar.','CÂMERA');return;
  }
  // Resume viewing only. Never send live-start, change zoom or close the focus panel.
  streamFailed=false;opened=lastFrame=performance.now();sequence=0;
  if(fallback)frames(++epoch);
  else{
   image.src=new URL('bridge/camera/live/stream',location.href).href;
   timer=setInterval(poll,1000);poll();
  }
 });
 $('#atlas-button').addEventListener('click',()=>{if(starting)stop();});
 globalThis.liveViewUI={activate,clear,stop};renderButton();
})();

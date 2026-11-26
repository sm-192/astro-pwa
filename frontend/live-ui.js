/* Live CCD1 frames only. No simulated images or exposure-loop fallback. */
'use strict';
(function(){
 const camera=globalThis.cameraControl;
 const image=document.createElement('img');image.id='live-image';image.alt='Live View da câmera no Pi';image.hidden=true;$('#stage').append(image);
 const bar=document.createElement('div');bar.className='live-toolbar glass';bar.id='live-toolbar';bar.hidden=true;
 bar.innerHTML='<button id="live-sky">Planetário</button><span id="live-status" role="status">Aguardando câmera…</span><div id="live-zoom" role="group" aria-label="Ampliação eletrônica da câmera" hidden><button data-live-zoom="1">1×</button><button data-live-zoom="5">5×</button><button data-live-zoom="10">10×</button></div><button id="live-stop">Parar Live View</button>';
 $('#stage').append(bar);
 let timer=null,loading=false,sequence=0,blobURL=null,lastFrame=0,epoch=0,starting=false,stopping=null;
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
   image.hidden=true;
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
 async function poll(){
  if(loading||document.hidden||!$('#stage').classList.contains('live-mode')||!camera.data?.live?.owned)return;
  loading=true;const generation=epoch;
  try{
   const url=new URL('bridge/camera/live/frame',location.href);if(url.origin!==location.origin)throw Error();url.searchParams.set('after',sequence);
   const r=await fetch(url,{method:'GET',cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(8000)});
   if(r.status===204){if(Date.now()-lastFrame>5000){image.hidden=true;$('#live-status').textContent='Aguardando frames reais da câmera…';}return;}
   if(!r.ok||!r.headers.get('Content-Type')?.startsWith('image/jpeg'))throw Error();
   const blob=await r.blob(),number=Number(r.headers.get('X-Frame-Sequence')),time=Number(r.headers.get('X-Frame-Time'));
   if(generation!==epoch||!$('#stage').classList.contains('live-mode'))return;
   if(!Number.isInteger(number)||number<=sequence||!Number.isFinite(time)||Date.now()-time>10000)throw Error();
   const nextURL=URL.createObjectURL(blob),next=new Image();next.src=nextURL;
   try{await next.decode();}catch(error){URL.revokeObjectURL(nextURL);throw error;}
   if(generation!==epoch||!$('#stage').classList.contains('live-mode')||document.hidden){URL.revokeObjectURL(nextURL);return;}
   const old=blobURL;blobURL=nextURL;image.src=blobURL;image.hidden=false;
   try{await image.decode();}finally{if(old)URL.revokeObjectURL(old);}
   if(generation!==epoch||!$('#stage').classList.contains('live-mode')||document.hidden)return;
   sequence=number;lastFrame=Date.now();
   $('#live-status').textContent='LIVE · '+image.naturalWidth+' × '+image.naturalHeight+' · frame '+sequence;$('#image-source').textContent='Live View · câmera real · resolução nativa · sem gravação';
  }catch{if(generation===epoch&&$('#stage').classList.contains('live-mode')){if(Date.now()-lastFrame>5000)image.hidden=true;$('#live-status').textContent='Sem novo frame confirmado · confira a conexão';}}
  finally{loading=false;}
 }
 function show(){
  globalThis.imagePreviewUI?.clear();
  leavePlanetarium();$('#stage').classList.add('live-mode');image.hidden=true;$('#demo-label').hidden=true;$('#image-source').textContent='Live View · aguardando câmera real';
  $('#utility-panel').hidden=true;bar.hidden=false;sequence=0;lastFrame=Date.now();epoch++;
  if(!timer)timer=setInterval(poll,300);renderButton();poll();
 }
 function clear(){
  epoch++;clearInterval(timer);timer=null;bar.hidden=true;image.hidden=true;$('#stage').classList.remove('live-mode');
  if(blobURL)URL.revokeObjectURL(blobURL);blobURL=null;renderButton();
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
 document.addEventListener('visibilitychange',()=>{if(document.hidden&&(camera.data?.live?.owned||starting))stop();});
 $('#atlas-button').addEventListener('click',()=>{if(starting)stop();});
 globalThis.liveViewUI={activate,clear,stop};renderButton();
})();

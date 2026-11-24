/* Live CCD1 frames only. No simulated images or exposure-loop fallback. */
'use strict';
(function(){
 const camera=globalThis.cameraControl;
 const image=document.createElement('img');image.id='live-image';image.alt='Live View da câmera no Pi';image.hidden=true;$('#stage').append(image);
 const bar=document.createElement('div');bar.className='live-toolbar glass';bar.id='live-toolbar';bar.hidden=true;
 bar.innerHTML='<button id="live-sky">Planetário</button><span id="live-status" role="status">Aguardando câmera…</span><button id="live-stop">Parar Live View</button>';
 $('#stage').append(bar);
 let timer=null,loading=false,sequence=0,blobURL=null,lastFrame=0,epoch=0;
 const cameraRender=camera.render.bind(camera),cameraOpen=camera.open.bind(camera);
 camera.render=function(){
  cameraRender();if(!this.real)return;
  const live=this.data?.live;
  if(live?.active||live?.owned){$('#shutter').disabled=true;$('#real-camera-start')?.setAttribute('disabled','');$('#real-camera-sim')?.setAttribute('disabled','');}
  if($('#real-camera-live')){
   $('#real-camera-live').disabled=this.busy||this.failure||!this.data?.armed||!this.data.ready||!live?.supported||Boolean(this.data.pendingCommand)||Boolean(this.data.run&&!['Complete','Idle','Aborted','Error'].includes(this.data.run.state));
   $('#real-camera-live').textContent=live?.owned?'Abrir Live View':'Iniciar Live View';
   $('#real-live-note').textContent=live?.error?'Live View interrompido: '+live.error:live?.supported?'Streaming informado pelo driver. Sem gravar frames de vídeo em disco.':'Este driver ainda não informou suporte a Live View.';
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
  $('#real-camera-live').onclick=async()=>{
   try{if(!camera.data?.live?.owned)await camera.command('live-start');show();}catch{}
  };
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
   const old=blobURL;blobURL=URL.createObjectURL(blob);image.src=blobURL;image.hidden=false;
   if(old)URL.revokeObjectURL(old);sequence=number;lastFrame=Date.now();
   $('#live-status').textContent='LIVE · frame '+sequence;$('#image-source').textContent='Live View · câmera real · sem gravação';
  }catch{image.hidden=true;$('#live-status').textContent='Sem frame confirmado · confira a conexão';}
  finally{loading=false;}
 }
 function show(){
  leavePlanetarium();$('#stage').classList.add('live-mode');image.hidden=true;$('#demo-label').hidden=true;$('#image-source').textContent='Live View · aguardando câmera real';
  $('#utility-panel').hidden=true;bar.hidden=false;sequence=0;lastFrame=Date.now();epoch++;
  if(!timer)timer=setInterval(poll,300);poll();
 }
 function clear(){
  epoch++;clearInterval(timer);timer=null;bar.hidden=true;image.hidden=true;$('#stage').classList.remove('live-mode');
  if(blobURL)URL.revokeObjectURL(blobURL);blobURL=null;
 }
 async function stop(){
  clear();showPlanetarium();try{if(camera.data?.live?.owned)await camera.command('live-stop');}catch{}
 }
 $('#live-sky').onclick=()=>stop();$('#live-stop').onclick=()=>stop();
 document.addEventListener('visibilitychange',()=>{if(document.hidden&&camera.data?.live?.owned)stop();});
 globalThis.liveViewUI={clear,stop};
})();

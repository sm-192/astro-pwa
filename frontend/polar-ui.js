/* Manual RA three-image polar alignment. All solutions come from the Pi. */
'use strict';
(function(){
 const camera=cameraControl;
 let data=null,selected='',pending=false,loading=false,timer=null,observerGPS=false;
 function syncGPS(force=false){
  if(!$('#polar-setup')||pending||data?.state==='solving')return;
  if(data?.observer&&!force){if($('#polar-gps-status'))$('#polar-gps-status').textContent='Localização fixada para esta medição. Um novo preparo usa o GPS atual.';return;}
  let gps=null;try{gps=globalThis.gpsObserverForControl();}catch{}
  for(const [key,id] of [['latitude','#polar-lat'],['longitude','#polar-lon'],['height','#polar-height']])if(gps)$(id).value=gps[key];else if(observerGPS)$(id).value='';
  observerGPS=Boolean(gps);
  if($('#polar-gps-status'))$('#polar-gps-status').textContent=gps?'Localização sincronizada automaticamente pelo GPS 3D.':'Sem GPS 3D recente. Aguarde o fix ou informe a localização manualmente.';
 }
 const errors={'invalid-observer':'Informe latitude, longitude, altitude e pressão válidas.',
  'observer-required':'Prepare a medição com a localização do equipamento.',
  'solver-unavailable':'Solver offline não disponível no Pi.','indexes-unavailable':'Os índices offline ainda não estão prontos.',
  'fits-utc-required':'A imagem precisa informar DATE-OBS em UTC e exposição válida.',
  'polar-needs-fits':'Use uma exposição FITS 2D para esta medição.',
  'image-not-solved':'Imagem não resolvida. Confira foco, estrelas, distância focal e cobertura dos índices.',
  'solver-timeout':'O solver atingiu o tempo limite. Confira a imagem e o campo informado.',
  'duplicate-measurement':'Use uma nova imagem após girar somente o eixo de AR.',
  'rotation-too-small':'As posições estão próximas demais. Refaça as medidas com maior rotação em AR.',
  'poor-rotation-geometry':'As três posições não permitem estimar o eixo com estabilidade.',
  'invalid-measurement-times':'Use três imagens em ordem de captura, dentro de 30 minutos.',
  'axis-too-far-from-pole':'Resultado inconsistente ou eixo muito distante do polo. Confira localização e movimentos apenas em AR.',
  'capture-writing':'O frame ainda está em gravação.','cancelled':'Solução cancelada.','polar-busy':'Aguarde ou cancele a solução atual.',
  'measurements-complete':'A medição terminou. Após ajustar a montagem, prepare uma nova medição.'};
 Object.assign(errors,{'refresh-time-window':'Referência vencida (15 minutos). Refaça as três medidas.',
  'refresh-orientation-required':'Refaça as três medidas para obter orientação WCS.',
  'tracking-mode-changed':'Tracking mudou. Refaça as três medidas.',
  'tracking-mode-mismatch':'O tracking informado difere do observado na montagem. Confira o estado real.',
  'refresh-too-far':'Correção fora da faixa esperada. Refaça a medição.',
  'equipment-operation-active':'Outra operação de equipamentos está em andamento.',
  'solver-busy':'Solver ocupado; aguarde.',
  'camera-not-armed':'Habilite a câmera real.',
  'capture-stop-unconfirmed':'Parada não confirmada. Confira o Ekos.'});
 const angle=n=>n.toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2,signDisplay:'exceptZero'})+'′';
 async function request(action,body){
  const url=new URL('bridge/polar'+(action?'/'+action:''),location.href);if(url.origin!==location.origin||!url.pathname.startsWith('/pwa/bridge/polar'))throw Error('Endereço inválido.');
  const options={method:body?'POST':'GET',cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(15000),headers:{Accept:'application/json'}};
  if(body){options.headers['Content-Type']='application/json';options.headers['X-Astroberry-CSRF']=data?.csrf||'';options.body=JSON.stringify({...body,requestId:Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('')});}
  const r=await fetch(url,options),result=await r.json();if(!r.ok)throw Error(errors[result.error]||'Não foi possível processar a medição.');return result;
 }
 async function refresh(){
  if(loading)return;loading=true;
  try{
   const value=await request('');if(value.schemaVersion!==1||value.source!=='polar-three-solves'||value.automaticMountCommands!==false||!Array.isArray(value.points))throw Error('Resposta do assistente polar inválida.');
   data=value;render();globalThis.polarCorrectionUI?.update(value);
  }catch(error){globalThis.polarCorrectionUI?.pause();if($('#polar-state'))$('#polar-state').textContent=error.message;}
  finally{loading=false;}
 }
 async function command(action,body={}){
  if(pending)return;pending=true;render();
  try{await request(action,body);}
  catch(error){globalThis.polarCorrectionUI?.pause();toast(error.message,'ALINHAMENTO POLAR');}
  finally{while(loading)await new Promise(resolve=>setTimeout(resolve,50));await refresh();pending=false;render();}
 }
 function render(){
  if(!$('#polar-panel'))return;
  const solving=data?.state==='solving',count=data?.points?.length||0;
  $('#polar-state').textContent=!data?'Consultando assistente no Pi…':data?.error?errors[data.error]||'Falha na medição.':solving?(data.phase==='capturing'?'Capturando FITS REAL no Pi…':'Resolvendo imagem no Pi…'):data?.state==='complete'?'Medição concluída · estimativa experimental':data?.observer?'Pronto para a imagem '+(count+1)+' de 3':'Informe a localização e prepare a medição.';
  $('#polar-instructions').textContent=count===0?'1. Estabilize tripé, câmera e montagem. Capture a primeira imagem de um campo com estrelas.':count<3?'Gire somente o eixo de AR cerca de 20–30°, no mesmo sentido. Mantenha DEC e tripé imóveis. Depois capture a imagem '+(count+1)+'.':'Ajuste manualmente os parafusos de altitude/azimute. Prepare uma nova medição para verificar a correção.';
  $('#polar-observer-readout').textContent=data?.observer?'Local usado: '+data.observer.latitude+'° / '+data.observer.longitude+'° · '+data.observer.height+' m · pressão '+data.observer.pressure+' hPa':'';
  $('#polar-setup').querySelectorAll('input,button').forEach(el=>el.disabled=pending||solving||!data);
  if(data?.observer&&!$('#polar-setup').dataset.observerLoaded){
   for(const [key,id] of [['latitude','#polar-lat'],['longitude','#polar-lon'],['height','#polar-height'],['pressure','#polar-pressure']])if(document.activeElement!==$(id))$(id).value=data.observer[key];
   $('#polar-setup').dataset.observerLoaded='true';
  }
  syncGPS();
  $('#polar-file').value=selected;
  $('#polar-measure').disabled=pending||solving||!data?.observer||!selected||count>=3;
  $('#polar-cancel').disabled=!solving||pending;
  const available=camera.real&&camera.data?.ready&&camera.data.armed&&!camera.active()&&!camera.data?.live?.active&&camera.data?.capabilities?.encodings.some(e=>e.id==='FITS');
  $('#polar-capture').disabled=pending||solving||!data?.observer||count>=3||!available||!data?.captureSupported;
  $('#polar-stop-capture').disabled=pending||!solving;
  $('#polar-camera-note').textContent=available?'O botão Capturar usa a câmera real habilitada; será uma exposição FITS.':'Para capturar aqui, habilite a câmera real no Ekos e pare o Live View. Também é possível usar FITS já salvos em Arquivos.';
  const points=$('#polar-points');points.replaceChildren();
  for(const [i,p] of (data?.points||[]).entries()){
   const row=document.createElement('li');row.textContent=(i+1)+'. AR '+p.raDegrees.toFixed(5)+'° · DEC '+p.decDegrees.toFixed(5)+'° · '+p.utc+' UTC';points.append(row);
  }
  $('#polar-result').hidden=!data?.result;
  if(data?.result){const r=data.result;
   $('#polar-total').textContent='Erro polar total estimado: '+r.totalErrorArcmin.toLocaleString('pt-BR',{maximumFractionDigits:2})+'′';
   $('#polar-corrections').textContent='Correção de altitude: '+angle(-r.altErrorArcmin)+' · correção de azimute geográfico: '+angle(-r.azErrorArcmin)+'. Eixo medido: AZ '+r.axisAzDegrees.toFixed(3)+'°, ALT '+r.axisAltDegrees.toFixed(3)+'°.';
  }
 }
 async function capture(){
  if(!$('#polar-exposure').reportValidity())return;
  const f=$('#polar-fov');if(!f.reportValidity())return;
  await command('capture',{fov:f.value===''?null:f.valueAsNumber,settings:{...camera.settings,camera:camera.data?.camera,quantity:1,frameType:'LIGHT',encoding:'FITS',target:'alinhamento-polar',exposure:$('#polar-exposure').valueAsNumber}});
 }
 function open(){
  utility('Alinhamento polar · 3 imagens',
   '<div id="polar-panel"><p class="profile-notice">Método de três soluções, baseado no KStars. Rotação de AR e ajustes MANUAIS; nenhum comando à montagem.</p>'+
   '<form id="polar-setup"><div class="capture-grid"><label>Latitude · °<input id="polar-lat" type="number" min="-89" max="89" step="any" required></label><label>Longitude · °<input id="polar-lon" type="number" min="-180" max="180" step="any" required></label></div>'+
   '<p id="polar-gps-status" class="hint"></p><details><summary>Localização e atmosfera · sincronização GPS automática</summary><div class="capture-grid"><label>Altitude · m<input id="polar-height" type="number" min="-500" max="9000" step="any" value="0" required></label><label>Pressão · hPa<input id="polar-pressure" type="number" min="0" max="1100" step="any" value="0" required></label></div><p class="hint">Pressão 0 desativa refração. O GPS 3D fornece altitude elipsoidal automaticamente. A localização é fixada ao preparar a medição, sem captura ou movimento.</p></details><button class="green" type="submit">Preparar nova medição</button></form>'+
   '<p id="polar-state" role="status"></p><p id="polar-observer-readout" class="hint"></p><p id="polar-instructions"></p><ol id="polar-points"></ol>'+
   '<div class="capture-grid"><label>Exposição · s<input id="polar-exposure" type="number" min="0.001" max="3600" step="any" required></label><label>Campo aproximado · °<input id="polar-fov" type="number" min="0.1" max="120" step="any"></label></div>'+
   '<button id="polar-capture" class="green">Capturar e medir · REAL</button><button id="polar-stop-capture">Interromper esta captura</button><button id="polar-open-camera">Configurar câmera</button><p id="polar-camera-note" class="hint"></p>'+
   '<label>FITS salvo no Pi<input id="polar-file" maxlength="1024" placeholder="Selecione uma imagem em Arquivos"></label><button id="polar-measure">Resolver esta imagem</button><button id="polar-cancel">Cancelar solução</button>'+
   '<section id="polar-result" hidden><h3 id="polar-total"></h3><p id="polar-corrections"></p><p class="hint">Valores angulares no horizonte local, não sentido de giro dos parafusos. Não há certificado de precisão ou alinhamento automático. Confirme com nova medição.</p></section>'+
   '<p class="hint">A PWA não chama o PAH nativo (não exportado pelo KStars 3.8). Usa solve-field offline e a mesma geometria de eixo por três posições. Índices iniciais para campos amplos; foco ruim, movimentos em DEC ou hora/localização incorretas invalidam a medição.</p></div>',()=>{
    $('#utility-panel').classList.add('capture-panel');
    for(const [key,id] of [['latitude','#polar-lat'],['longitude','#polar-lon'],['height','#polar-height'],['pressure','#polar-pressure']])if(data?.observer)$(id).value=data.observer[key];
    $('#polar-exposure').value=camera.settings.exposure;$('#polar-fov').value=Math.min(120,F.fieldOfView(state.focal,state.camera).width).toFixed(2);
    if(camera.data?.capabilities){$('#polar-exposure').min=camera.data.capabilities.exposure.min;$('#polar-exposure').max=camera.data.capabilities.exposure.max;}
    $('#polar-setup').onsubmit=e=>{e.preventDefault();syncGPS(true);if(!e.target.reportValidity())return;command('reset',{observer:{latitude:$('#polar-lat').valueAsNumber,longitude:$('#polar-lon').valueAsNumber,height:$('#polar-height').valueAsNumber,pressure:$('#polar-pressure').valueAsNumber}});};
    $('#polar-file').oninput=e=>{selected=e.target.value;render();};
    $('#polar-measure').onclick=()=>{const f=$('#polar-fov');if(!f.reportValidity())return;command('measure',{path:selected,fov:f.value===''?null:f.valueAsNumber});};
    $('#polar-cancel').onclick=()=>command('cancel');$('#polar-capture').onclick=capture;$('#polar-open-camera').onclick=()=>camera.real?camera.open():camera.enter();render();refresh();
    $('#polar-stop-capture').onclick=()=>command('cancel');
   });
  if(!timer)timer=setInterval(async()=>{if(data?.state==='solving'||globalThis.polarCorrectionUI?.continuous||$('#polar-panel')&&!$('#utility-panel').hidden)await refresh();globalThis.polarCorrectionUI?.tick();},2000);
 }
 const cameraRender=camera.render.bind(camera);
 camera.render=function(){cameraRender();render();};
 $('#polar-button').addEventListener('click',open);
 if(typeof skyObserver!=='undefined')skyObserver.subscribe(()=>syncGPS());
 globalThis.polarAlignmentUI={open,command,async cancel(){if(!data)await refresh();return request('cancel',{});},get snapshot(){return data;},get busy(){return pending||loading;},useImage(path){selected=path;open();}};
})();

/* Native Ekos mount. Explicit enable and commands; no simulated fallback. */
'use strict';
(function(){
 let data=null,enabled=true,loading=false,pending=false,timer=null;
 let piOnline=null,missedChecks=0;
 async function checkPi(){
  // Equipment errors and busy responses do not establish loss of the Pi.
  try{
   const response=await fetch('/pwa/bridge/health',{cache:'no-store',signal:AbortSignal.timeout(2500)});
   if(response.ok&&(await response.json()).realOnly===true){piOnline=true;missedChecks=0;return;}
  }catch{}
  if(++missedChecks>=2)piOnline=false;
 }
 let observer=null,observerGPS=false;
 function syncGPS(){
  if(pending||['slewing','parking'].includes(data?.state)){if($('#real-mount-gps-status'))$('#real-mount-gps-status').textContent='Localização fixada para a operação atual.';return;}
  let gps=null;try{gps=globalThis.gpsObserverForControl();}catch{}
  if(gps){observer=gps;observerGPS=true;}
  else if(observerGPS){observer=null;observerGPS=false;for(const id of ['#real-mount-lat','#real-mount-lon','#real-mount-height'])if($(id))$(id).value='';}
  for(const [key,id] of [['latitude','#real-mount-lat'],['longitude','#real-mount-lon'],['height','#real-mount-height']])if($(id)){$(id).readOnly=Boolean(gps);if(gps)$(id).value=gps[key];}
  if(!gps){observer=globalThis.polarAlignmentUI?.snapshot?.observer||null;observerGPS=false;}
  if($('#real-mount-gps-status'))$('#real-mount-gps-status').textContent=gps?'Localização GPS':observer?'Localização do alinhamento polar':'Configure a localização no alinhamento polar ou aguarde o GPS.';
 }
 const errors={'ekos-not-ready':'Aguardando a montagem no Ekos.',
  'select-one-ekos-mount':'Conecte e selecione uma única montagem no Ekos.',
  'mount-not-armed':'Conecte a montagem.',
  'mount-parked':'Montagem estacionada. Confira o equipamento antes de desestacionar.',
  'enable-native-altitude-limits':'Configure e ative os limites de altitude abaixo.',
  'target-outside-limits':'Alvo fora dos limites de altitude/ângulo horário desta etapa.',
  'observer-clock-mismatch':'Localização/horário divergem do KStars. Confira antes de mover.',
  'mount-not-idle':'Montagem ocupada ou em alerta.',
  'mount-read-unavailable':'Leitura da montagem indisponível. Atualize antes de comandar.',
  'camera-state-unavailable':'Confira câmera, fila e Live View antes de movimentar.',
  'equipment-operation-active':'Existe outra operação de câmera/montagem em andamento.',
  'mount-ownership-lost':'A montagem mudou. Confira o Ekos.',
  'mount-stop-unconfirmed':'Parada não confirmada. Confira o controle da montagem.',
  'cancelled':'Operação cancelada.'};
 async function request(action,body){
  const url=new URL('bridge/mount'+(action?'/'+action:''),location.href);
  if(url.origin!==location.origin||!url.pathname.startsWith('/pwa/bridge/mount'))throw Error('Endereço inválido.');
  const options={method:body?'POST':'GET',cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(12000),headers:{Accept:'application/json'}};
  if(body){options.headers['Content-Type']='application/json';options.headers['X-Astroberry-CSRF']=data?.csrf||'';options.body=JSON.stringify({...body,requestId:Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('')});}
  const r=await fetch(url,options),value=await r.json();if(!r.ok)throw Error(errors[value.error]||(body?'Comando não confirmado. Confira o Ekos.':'Leitura da montagem indisponível.'));return value;
 }
 async function refresh(){
  if(loading)return;loading=true;
  try{const s=await request('');if(s.schemaVersion!==1||s.source!=='ekos-mount'||s.simulated!==false)throw Error('Resposta da montagem inválida.');
   piOnline=true;missedChecks=0;
   if(!s.ready&&['ekos-not-ready','mount-read-unavailable'].includes(s.error)){
    const link=await fetch('/pwa/bridge/mount-link',{cache:'no-store',signal:AbortSignal.timeout(3000)}).then(r=>r.ok?r.json():null).catch(()=>null);
    s.linked=link?.source==='onstep-link'&&link.native?.connected===true&&link.native.driverReady===true;
   }
   data=s;render();}
  catch(error){data={...data,linked:false,ready:false,armed:false,mount:null,error:'mount-read-unavailable'};render();await checkPi();render();if($('#real-mount-status'))$('#real-mount-status').textContent=error.message;}
  finally{loading=false;}
 }
 async function command(action,body={}){
  if(pending)return;pending=true;render();
  if(['goto','park','unpark','release'].includes(action))globalThis.polarCorrectionUI?.pause();
  try{await request(action,body);if(action==='arm')enabled=true;if(action==='release')enabled=true;}
  catch(error){toast(error.message,'MONTAGEM EKOS');}
  finally{while(loading)await new Promise(r=>setTimeout(r,50));await refresh();pending=false;render();}
 }
 function render(){
  syncGPS();
  const real=enabled,m=data?.mount;
  const camera=Boolean(!cameraControl.failure&&cameraControl.data?.ready);
  const mount=Boolean(data?.ready||data?.linked);
  const online=piOnline===true||Boolean(cameraControl.data&&!cameraControl.failure);
  const connected=[camera&&'Câmera',mount&&'OnStep'].filter(Boolean);
  const button=$('#connection-button');
  const label=online?'Pi online':piOnline===false?'Sem resposta':'Conexão';
  button.querySelector('span').textContent=label;
  button.title=[label,...connected].join(' · ');
  button.setAttribute('aria-label',button.title+' · Abrir conexões');
  button.style.color=online?'':'#ffb454';
  document.querySelectorAll('.simulation').forEach(el=>{
   el.textContent=connected.length===2?'CONECTADO':connected.length?connected[0].toUpperCase():online?'SEM EQUIPAMENTO':'SEM LEITURA';
   el.style.color=connected.length?'':'#ffb454';
  });
  $('#mount-panel .panel-head small').textContent=data?.ready?'EKOS':data?.linked?'INDI':'INDISPONIVEL';
  $('#mount-panel').setAttribute('aria-label','Montagem real pelo Ekos');
  document.querySelectorAll('[data-direction],#mount-speed').forEach(el=>el.disabled=true);
  for(const id of ['#sky-goto','#mosaic-goto','#atlas-goto','#sky-plan-goto']){if($(id))$(id).textContent='GoTo';}
  if(real){$('#mount-ra').value=m?AstroAtlas.formatRA(m.raHoursEOD):'—';$('#mount-dec').value=m?AstroAtlas.formatDec(m.decDegreesEOD):'—';}
  if(!$('#real-mount-status'))return;
  $('#real-mount-status').textContent=!data?'Consultando montagem no Pi…':data.error?errors[data.error]||data.error:data.state==='slewing'?'Montagem em movimento…':m?m.device+' · '+(m.parked?'estacionada':m.slewStatus===2?'em movimento':'disponível'):'Montagem indisponível.';
  if(data?.linked)$('#real-mount-status').textContent='OnStep conectada ao INDI · GoTo aguardando o Ekos.';
  $('#real-mount-coordinates').textContent=m?'AR EOD '+AstroAtlas.formatRA(m.raHoursEOD)+' · DEC EOD '+AstroAtlas.formatDec(m.decDegreesEOD)+' · ALT '+m.altitude.toFixed(2)+'° · AZ '+m.azimuth.toFixed(2)+'°':'';
  $('#real-mount-park').disabled=pending||!data?.ready||data.state==='slewing'||data.state==='parking';$('#real-mount-unpark').disabled=pending||!data?.ready||!m?.parked;
  $('#real-mount-limits').disabled=pending||!data?.ready;$('#real-mount-goto').disabled=pending||!real||!data?.ready||!state.target||data.state==='slewing';
  $('#real-mount-target').textContent=state.target?'Destino: '+state.target.designation:'Selecione um alvo no planetário.';
  if($('#real-mount-home-status'))$('#real-mount-home-status').textContent=m?.home?.sensorSearchAdvertised?'Home: sensores ainda não validados.':'';
  $('#real-mount-native-limits').textContent=m?'Limites do Ekos: '+(m.limitsEnabled?m.limits.join('° a ')+'°':'desativados'):'';
 }
 async function readObserver(){
  syncGPS();
  if(!observer)observer=await globalThis.polarAlignmentUI?.observer();
  if(!observer)throw Error('Configure a localização no alinhamento polar ou aguarde o GPS.');
  return {...observer,pressure:0};
 }
 function open(){
  utility('Montagem',
   '<p id="real-mount-status" role="status"></p><p id="real-mount-coordinates"></p><p id="real-mount-home-status" class="hint"></p>'+
   '<button id="real-mount-test">Movimento manual</button>'+
   '<div class="capture-actions"><button id="real-mount-park">Estacionar</button><button id="real-mount-unpark">Desestacionar</button></div>'+
   '<p id="real-mount-gps-status" class="hint"></p>'+
   '<div class="capture-grid"><label>Altitude mínima · °<input id="real-mount-min" type="number" min="15" max="75" value="20" required></label><label>Altitude máxima · °<input id="real-mount-max" type="number" min="20" max="85" value="85" required></label></div><button id="real-mount-limits">Aplicar e ativar limites no Ekos</button><p id="real-mount-native-limits"></p>'+
   '<p id="real-mount-target"></p><button id="real-mount-goto" class="green">Executar GoTo</button><button id="real-mount-center">GoTo e centralizar por imagem…</button><button id="real-mount-stop">Parar operação da PWA</button>',()=>{
    $('#utility-panel').classList.add('capture-panel');
    $('#real-mount-test').onclick=()=>globalThis.mountLinkUI?.openMotors();
      $('#real-mount-park').onclick=()=>command('park');$('#real-mount-unpark').onclick=()=>command('unpark');
    $('#real-mount-limits').onclick=()=>{const a=$('#real-mount-min'),b=$('#real-mount-max');if(a.reportValidity()&&b.reportValidity())command('limits',{minimum:a.valueAsNumber,maximum:b.valueAsNumber});};
    $('#real-mount-goto').onclick=async()=>{
     try{const site=await readObserver(),t=state.target;if(!t)return;command('goto',{observer:site,target:{name:t.designation,raDegrees:t.ra*15,decDegrees:t.dec,frame:t.frame||'J2000'}});}
     catch(error){toast(error.message,'MONTAGEM EKOS');}
    };
    $('#real-mount-center').onclick=async()=>{try{await readObserver();plateAlignmentUI.open();}catch(error){toast(error.message,'MONTAGEM EKOS');}};
    $('#real-mount-stop').onclick=async()=>{
     globalThis.polarCorrectionUI?.pause();
     try{await plateAlignmentUI.cancel();}catch(error){toast(error.message,'PARADA');}
     await command('cancel');try{await polarAlignmentUI.cancel();}catch(error){toast(error.message,'PARADA');}
    };
    render();refresh();
   });
  if(!timer)timer=setInterval(()=>{if(enabled||$('#real-mount-status')&&!$('#utility-panel').hidden)refresh();},4000);
 }
 const button=document.createElement('button');button.type='button';button.textContent='Montagem';button.onclick=open;$('#mount-panel .mount-scroll').append(button);
 simulateTargetGoto=async function(id=targetSession.selected?.id){
  if(!enabled){open();return false;}
  if(planningState.mode){toast('Confirme ou cancele o planejamento.');return false;}
  if(id&&!selectSessionTarget(id))return false;open();return false;
 };
 const sessionRender=renderSessionTarget;renderSessionTarget=function(){sessionRender();render();};
 const cameraRender=cameraControl.render.bind(cameraControl);cameraControl.render=function(){cameraRender();render();};
 if(typeof skyObserver!=='undefined')skyObserver.subscribe(syncGPS);
 globalThis.mountControlUI={open,refresh,start(){if(!timer)timer=setInterval(refresh,4000);refresh();},get connected(){return Boolean(data?.ready||data?.linked);},get active(){return ['slewing','parking'].includes(data?.state);},get enabled(){return enabled;},get armed(){return enabled&&data?.armed===true;},get observer(){syncGPS();return observer;}};
})();

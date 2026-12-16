/* Bluetooth is handled by the Pi; motors remain behind explicit bench arming. */
'use strict';
(function(){
 let data=null,pending=false,reading=false,csrf='';
 const labels={'bluetooth-unavailable':'Bluetooth indisponível no Pi.','pair-onstepx-first':'Pareie a ONSTEPX primeiro.',
  'select-one-onstepx':'Selecione uma ONSTEPX encontrada.','pairing-failed':'Pareamento falhou. Confira o PIN e a controladora.',
  'mount-stop-unconfirmed':'Parada não confirmada. Confira os motores e a controladora.',
  'disable-equipment-first':'Desabilite os controles reais de câmera/montagem antes de usar a bancada.',
  'bench-not-armed':'Habilite o teste de bancada novamente.','mount-not-idle-or-parked':'Montagem ocupada ou estacionada.',
  'mount-connect-or-stop-unconfirmed':'Conexão/parada não confirmada. Verifique a OnStep.',
  'onstep-controller-error':'A OnStep reporta um erro. Confira a mensagem abaixo antes de movimentar.',
  'mount-link-busy':'Aguarde a operação atual; Parar tudo continua disponível.'};
 const id=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('');
 function bridgeUrl(action=''){
  const url=new URL('/pwa/bridge/mount-link'+(action?'/'+action:''),location.href);
  if(url.origin!==location.origin)throw Error('Origem da conexão inválida.');
  return url.href;
 }
 function render(){
  if(!$('#link-status'))return;
  const n=data?.native,b=data?.bluetooth,working=pending||data?.state!=='idle';
  $('#link-status').textContent=data?(labels[data.error]||data.error||(n?.connected?'Montagem conectada ao INDI.':'Montagem desconectada.'))+' '+(data.state!=='idle'?'Operação: '+data.state:''):'Consultando Bluetooth e driver...';
  $('#link-native').textContent=n?.connected?'Rastreio: '+(n.tracking?'ligado':'desligado')+' · eixos: '+(n.moving?'em movimento':'parados')+(n.parked?' · ESTACIONADA':'')+(n.controllerError&&n.controllerError!=='None'?' · OnStep: '+n.controllerError:''):'Driver OnStep aguardando conexão.';
  $('#link-ekos').textContent=data?.ekosError?'Ekos: '+data.ekosError+' · use Conexão para revisar o perfil.':n?.connected?'A conexão anexa o perfil existente OnStep/GPSD ao Ekos.':'';
  const select=$('#link-device'),selected=select.value,devices=b?.devices||[];
  if(JSON.stringify(devices.map(d=>[d.address,d.paired,d.connected]))!==select.dataset.devices){
   select.replaceChildren();for(const d of devices){const o=document.createElement('option');o.value=d.address;o.textContent=d.name+(devices.length>1?' · '+d.address.slice(-8):'')+' · '+(d.paired?'pareada':'não pareada')+(d.connected?' · link ativo':'');select.append(o);}
   if(devices.some(d=>d.address===selected))select.value=selected;
   select.dataset.devices=JSON.stringify(devices.map(d=>[d.address,d.paired,d.connected]));
  }
  $('#link-scan').disabled=working;$('#link-pair').disabled=working||!devices.length||n?.connected;
  $('#link-connect').disabled=working||!devices.some(d=>d.address===select.value&&d.paired);
  $('#link-disconnect').disabled=working||!n?.connected;
  $('#link-arm').disabled=working||!n?.connected||!$('#link-bench-check').checked;
  $('#link-bench-state').textContent=data?.benchArmed?'BANCADA habilitada · expira em '+data.benchSeconds+' s':'Controles dos motores desabilitados.';
  for(const button of document.querySelectorAll('[data-link-direction]'))button.disabled=working||!data?.benchArmed||!n?.connected;
  $('#link-tracking').disabled=working||!data?.benchArmed||!n?.connected;
  const rates=$('#link-rate'),oldRate=rates.value,count=Math.min(8,Math.max(0,(n?.rates?.length||0)-2));
  if(rates.options.length!==count){rates.replaceChildren();for(let i=0;i<count;i++){const o=document.createElement('option');o.value=i;o.textContent=n?.rateLabels?.[i]||'Velocidade '+(i+1);rates.append(o);}if(Number(oldRate)<count)rates.value=oldRate;}
 }
 async function refresh(){
  if(reading||document.hidden)return;reading=true;
  try{const r=await fetch(bridgeUrl(),{cache:'no-store',signal:AbortSignal.timeout(6000)});if(!r.ok)throw Error();data=await r.json();csrf=data.csrf;render();}
  catch{data=null;render();if($('#link-status'))$('#link-status').textContent='Não foi possível consultar a montagem. Os testes têm parada automática.';}
  finally{reading=false;}
 }
 async function command(action,extra={}){
  if(pending&&!['stop','release'].includes(action))return;
  pending=true;render();
  try{
   if(!csrf)throw Error('Aguarde a leitura da conexão.');
   const r=await fetch(bridgeUrl(action),{method:'POST',headers:{'Content-Type':'application/json','X-Astroberry-CSRF':csrf},
    body:JSON.stringify({...extra,requestId:id()}),signal:AbortSignal.timeout(12000)});
   const value=await r.json();if(!r.ok)throw Error(labels[value.error]||value.error||'Comando não confirmado.');
   if(data&&['stop','release'].includes(action))data.benchArmed=false;
   if(data&&!['arm','stop','release'].includes(action))data.state=action;
  }catch(e){toast(e.message,'MONTAGEM');}
  finally{pending=false;await refresh();render();}
 }
 function open(){
  utility('OnStepX · Bluetooth e motores',
   '<p id="link-status" role="status"></p><p id="link-native"></p><p id="link-ekos" class="hint"></p>'+
   '<label>Controladora<select id="link-device"></select></label><div class="capture-actions"><button id="link-scan">Buscar ONSTEPX</button><button id="link-pair">Parear</button></div>'+
   '<label>PIN Bluetooth, se necessário<input id="link-pin" type="password" maxlength="16" autocomplete="off" placeholder="PIN da controladora"></label>'+
   '<div class="capture-actions"><button id="link-connect" class="green">Conectar montagem</button><button id="link-disconnect">Desconectar</button></div>'+
   '<fieldset><legend>Teste de motores em bancada</legend><label><input id="link-bench-check" type="checkbox"> Confirmo: motores livres, fora da montagem.</label><button id="link-arm">Habilitar controles de bancada</button><p id="link-bench-state" class="hint"></p>'+
   '<div class="capture-grid"><label>Velocidade<select id="link-rate"></select></label><label>Duração do pulso<select id="link-duration"><option value="0.4">0,4 s</option><option value="1">1 s</option><option value="2">2 s</option><option value="30">30 s ? bancada</option></select></label></div><div class="link-axes"><span>RA</span><button data-link-direction="east">Leste</button><button data-link-direction="west">Oeste</button><span>DEC</span><button data-link-direction="north">Norte</button><button data-link-direction="south">Sul</button></div>'+
   '<p class="hint">Cada toque movimenta pela duração escolhida e para automaticamente. As direções físicas precisam ser conferidas na montagem.</p><button id="link-tracking">Testar rastreio · 10 s</button></fieldset>'+
   '<button id="link-stop" class="link-stop">Parar tudo / desabilitar bancada</button><button id="link-astronomy">GoTo, limites e alinhamento…</button><p class="hint">Sem GoTo, Park ou Home automáticos ao conectar. O driver pode iniciar rastreio na conexão; o Pi solicita e confirma a parada antes de liberar os controles. Perda do rádio pode impedir a entrega da parada: supervisione a bancada.</p>',()=>{
    $('#utility-panel').classList.add('capture-panel','mount-link-panel');
    $('#link-scan').onclick=()=>command('scan');
    $('#link-pair').onclick=()=>{const pin=$('#link-pin').value;$('#link-pin').value='';command('pair',{address:$('#link-device').value,pin});};
    $('#link-connect').onclick=()=>command('connect',{address:$('#link-device').value});
    $('#link-disconnect').onclick=()=>command('disconnect',{address:$('#link-device').value});
    $('#link-bench-check').onchange=render;
    $('#link-arm').onclick=()=>command('arm',{benchConfirm:'MOTORES EM BANCADA'});
    for(const button of document.querySelectorAll('[data-link-direction]'))button.onclick=()=>command('jog',{direction:button.dataset.linkDirection,rate:Number($('#link-rate').value),duration:Number($('#link-duration').value)});
    $('#link-tracking').onclick=()=>command('tracking');$('#link-stop').onclick=()=>command('stop');
    $('#link-astronomy').onclick=async()=>{if(data?.benchArmed)await command('release');mountControlUI.open();};
    render();refresh();
   });
 }
 $('#mount-link-button').addEventListener('click',open);
 $('#mount-button').addEventListener('click',event=>{event.preventDefault();event.stopImmediatePropagation();open();},true);
 setInterval(()=>{if($('#link-status')&&!$('#utility-panel').hidden)refresh();},1500);
 function leave(){if(data?.benchArmed||['jog','tracking'].includes(data?.state))command('stop');}
 window.addEventListener('pagehide',leave);document.addEventListener('visibilitychange',()=>{if(document.hidden)leave();});
 globalThis.mountLinkUI={open,refresh};
})();

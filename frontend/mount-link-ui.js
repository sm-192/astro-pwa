/* Bluetooth is handled by the Pi; motors remain behind explicit bench arming. */
'use strict';
(function(){
 let data=null,pending=false,reading=null,switching=false,csrf='',intent=0,readEpoch=0,view='bluetooth';
 const labels={'bluetooth-unavailable':'Bluetooth indisponível no Pi.','pair-onstepx-first':'Pareie a ONSTEPX primeiro.',
  'select-one-onstepx':'Selecione uma ONSTEPX encontrada.','pairing-failed':'Pareamento falhou. Confira o PIN e a controladora.',
  'mount-stop-unconfirmed':'Parada não confirmada. Confira os motores e a controladora.',
  'mount-worker-stop-unconfirmed':'O comando anterior ainda não encerrou. Use Parar tudo e confira os motores.',
  'motor-stop-unconfirmed':'Parada não confirmada. Novos movimentos estão bloqueados.',
  'motor-intent-expired':'O controle foi interrompido. Aguarde a leitura atual e toque novamente.',
  'disable-equipment-first':'Desabilite os controles reais de câmera/montagem antes de usar a motores.',
  'bench-not-armed':'Habilite o teste de motores novamente.','mount-not-idle-or-parked':'Montagem ocupada ou estacionada.',
  'mount-connect-or-stop-unconfirmed':'Conexão/parada não confirmada. Verifique a OnStep.',
  'onstep-controller-error':'A OnStep reporta um erro. Confira a mensagem abaixo antes de movimentar.',
  'meridian-recovery-required':'Ative a recuperação de meridiano para solicitar pulsos curtos de RA.',
  'invalid-meridian-recovery':'Recuperação permite somente RA, por até 2 s, entre 2× e 48×.',
  'meridian-recovery-not-needed':'O erro de meridiano não está mais presente. Desmarque a recuperação.',
  'equipment-operation-active':'Outra operação está usando os equipamentos. Aguarde e tente novamente.',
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
  $('#link-status').textContent=pending?'Enviando comando…':data?(labels[data.error]||data.error||(n?.connected?'Montagem conectada ao INDI.':'Montagem desconectada.'))+' '+(data.state!=='idle'?'Operação: '+(data.phase||data.state):''):'Consultando Bluetooth e driver...';
  $('#link-native').textContent=view==='bluetooth'?(n?.connected?'Comunicação com a OnStep estabelecida.':'Aguardando conexão com a OnStep.'):n?.connected?'Rastreio: '+(n.tracking?'ligado':'desligado')+' · eixos: '+(n.moving?'em movimento':'parados')+(n.parked?' · ESTACIONADA':'')+(n.controllerError&&n.controllerError!=='None'?' · OnStep: '+n.controllerError:''):'Conecte a montagem pelo painel Bluetooth.';
  $('#link-ekos').textContent=data?.ekosError?'Ekos: '+data.ekosError+' · use Conexão para revisar o perfil.':'';
  if(view!=='bluetooth'&&n?.diagnostics?.controllerFault==='meridian-limit')$('#link-native').textContent+=' · Limite de meridiano: use recuperação manual de RA. A OnStep mantém seus limites e decide quais sentidos aceita. Não redefina Home para apagar o erro.';
  const select=$('#link-device'),devices=b?.devices||[];
  if(select){
  const selected=select.value;
  if(JSON.stringify(devices.map(d=>[d.address,d.paired,d.connected]))!==select.dataset.devices){
   select.replaceChildren();for(const d of devices){const o=document.createElement('option');o.value=d.address;o.textContent=d.name+(devices.length>1?' · '+d.address.slice(-8):'')+' · '+(d.paired?'pareada':'não pareada')+(d.connected?' · link ativo':'');select.append(o);}
   if(devices.some(d=>d.address===selected))select.value=selected;
   select.dataset.devices=JSON.stringify(devices.map(d=>[d.address,d.paired,d.connected]));
  }
  $('#link-scan').disabled=working;$('#link-pair').disabled=working||!devices.length||n?.connected;
  $('#link-connect').disabled=working||!devices.some(d=>d.address===select.value&&d.paired);
  $('#link-disconnect').disabled=working||!n?.connected;
  }
  if(!$('#link-arm'))return;
  $('#link-arm').disabled=working||!n?.connected||!$('#link-bench-check').checked;
  $('#link-bench-state').textContent=data?.benchArmed?'Teste de motores habilitado.':'Controles dos motores desabilitados.';
  for(const button of document.querySelectorAll('[data-link-direction]'))button.disabled=pending||switching||!['idle','jog'].includes(data?.state)||!data?.benchArmed||!n?.connected;
  $('#link-tracking').disabled=working||!data?.benchArmed||!n?.connected;
  const recovery=$('#link-meridian-recovery');
  if(recovery){recovery.disabled=n?.diagnostics?.controllerFault!=='meridian-limit';if(recovery.disabled)recovery.checked=false;}
  if(n?.diagnostics?.controllerFault==='meridian-limit')$('#link-tracking').disabled=true;
  const rates=$('#link-rate'),oldRate=rates.value,count=n?.rates?.length||0;
  if(rates.options.length!==count){rates.replaceChildren();for(let i=0;i<count;i++){const o=document.createElement('option');o.value=i;o.textContent=(n?.rateLabels?.[i]||'Velocidade '+(i+1))+(i===count-1?' · GoTo':'');rates.append(o);}if(oldRate!==''&&Number(oldRate)<count)rates.value=oldRate;else if(count)rates.value=String(count-1);}
  const recovering=Boolean(recovery?.checked),duration=$('#link-duration');
  for(let i=0;i<rates.options.length;i++)rates.options[i].disabled=recovering&&(i<3||i>7);
  if(recovering&&count>=4)rates.value=String(Math.max(3,Math.min(Number(rates.value),7,count-1)));
  for(const option of duration.options)option.disabled=recovering&&Number(option.value)>2;
  if(recovering&&Number(duration.value)>2)duration.value='2';
 }
 async function refresh(force=false){
  if(reading){await reading;if(force)return refresh();return;}
  if(document.hidden)return;
  const epoch=readEpoch;
  reading=(async()=>{
   try{const r=await fetch(bridgeUrl(),{cache:'no-store',signal:AbortSignal.timeout(6000)});if(!r.ok)throw Error();const value=await r.json();if(epoch!==readEpoch)return;data=value;csrf=data.csrf;render();}
   catch{if(epoch!==readEpoch)return;data=null;render();if($('#link-status'))$('#link-status').textContent='Não foi possível consultar a montagem. Os testes têm parada automática.';}
  })();
  try{await reading;}finally{reading=null;}
 }
 async function command(action,extra={}){
  if(pending&&!['stop','release'].includes(action))return;
  pending=true;render();
  const commandEpoch=++readEpoch;
  try{
   if(!csrf)throw Error('Aguarde a leitura da conexão.');
   const r=await fetch(bridgeUrl(action),{method:'POST',headers:{'Content-Type':'application/json','X-Astroberry-CSRF':csrf},
    body:JSON.stringify({...extra,...(['arm','jog','tracking'].includes(action)?{epoch:data?.controlEpoch}:{}),requestId:id()}),signal:AbortSignal.timeout(20000)});
   const value=await r.json();if(!r.ok)throw Error(labels[value.error]||value.error||'Comando não confirmado.');
   if(commandEpoch!==readEpoch)return false;
   if(data&&Number.isInteger(value.controlEpoch))data.controlEpoch=value.controlEpoch;
   if(data&&value.state)data.state=value.state;
   if(data&&['stop','release'].includes(action)&&!extra.keepEnabled)data.benchArmed=false;
   if(data&&!['arm','stop','release'].includes(action))data.state=action;
   return true;
  }catch(e){toast(e.message,'MONTAGEM');return false;}
  finally{pending=false;await refresh(true);render();}
 }
 async function jog(direction){
  if(pending||switching)return;
  const currentIntent=++intent;
  const extra={direction,rate:Number($('#link-rate').value),duration:Number($('#link-duration').value)};
  if($('#link-meridian-recovery')?.checked){
   if(!['east','west'].includes(direction)){toast('Recuperação de meridiano: use apenas RA.','MONTAGEM');return;}
   extra.recoveryConfirm='RECUPERAR MERIDIANO';extra.duration=Math.min(extra.duration,2);extra.rate=Math.max(3,Math.min(extra.rate,7));
  }
  if(data?.state==='jog'){
   switching=true;render();
   try{
    if(!await command('stop',{keepEnabled:true}))return;
    const deadline=performance.now()+10000;
    while(data?.state!=='idle'&&performance.now()<deadline){await new Promise(r=>setTimeout(r,150));await refresh();}
    if(currentIntent!==intent)return;
    if(data?.state!=='idle'||!data?.benchArmed){toast('Aguarde a parada e habilite o teste novamente.','MONTAGEM');return;}
   }finally{switching=false;render();}
  }
  await command('jog',extra);
 }
 function open(mode='bluetooth'){
  if(mode!==view&&(pending||data?.benchArmed))leave();
  view=mode;
  const transport='<label>Controladora<select id="link-device"></select></label><div class="capture-actions"><button id="link-scan">Buscar ONSTEPX</button><button id="link-pair">Parear</button></div>'+
   '<label>PIN Bluetooth, se necessário<input id="link-pin" type="password" maxlength="16" autocomplete="off" placeholder="PIN da controladora"></label>'+
   '<div class="capture-actions"><button id="link-connect" class="green">Conectar montagem</button><button id="link-disconnect">Desconectar</button></div>';
  const motors='<button id="link-open-bluetooth">Abrir conexão Bluetooth</button>'+
   '<fieldset><legend>Testar motores</legend><label><input id="link-bench-check" type="checkbox"> Confirmo: motores livres, fora da montagem.</label><button id="link-arm">Habilitar teste de motores</button><p id="link-bench-state" class="hint"></p>'+
   '<div class="capture-grid"><label>Velocidade<select id="link-rate"></select></label><label>Duração do pulso<select id="link-duration"><option value="0.4">0,4 s</option><option value="1">1 s</option><option value="2">2 s</option><option value="30">30 s</option></select></label></div><div class="link-axes"><span>RA</span><button data-link-direction="east">Leste</button><button data-link-direction="west">Oeste</button><span>DEC</span><button data-link-direction="north">Norte</button><button data-link-direction="south">Sul</button></div>'+
   '<p class="hint">Cada toque inicia um pulso com parada automática. Para inverter, toque no outro sentido: o eixo para antes de reiniciar. Max usa a velocidade de GoTo da OnStep, sem apontar para um alvo. Confira os sentidos físicos.</p><label><input id="link-meridian-recovery" type="checkbox"> Recuperar limite de meridiano: RA, até 2 s, máximo 48×. Confirmo supervisão dos eixos.</label><button id="link-tracking">Testar rastreio · 10 s</button></fieldset>'+
   '<button id="link-stop" class="link-stop">Parar tudo / desabilitar motores</button><button id="link-astronomy">Voltar à montagem</button><p class="hint">Perda do rádio pode impedir a entrega da parada: supervisione os motores.</p>';
  utility(view==='bluetooth'?'Bluetooth':'Montagem · Testar motores',
   '<p id="link-status" role="status"></p><p id="link-native"></p><p id="link-ekos" class="hint"></p>'+(view==='bluetooth'?transport:motors),()=>{
    $('#utility-panel').classList.add('capture-panel','mount-link-panel');
    if(view==='bluetooth'){
    $('#link-scan').onclick=()=>command('scan');
    $('#link-pair').onclick=()=>{const pin=$('#link-pin').value;$('#link-pin').value='';command('pair',{address:$('#link-device').value,pin});};
    $('#link-connect').onclick=()=>command('connect',{address:$('#link-device').value});
    $('#link-disconnect').onclick=()=>command('disconnect',{address:$('#link-device').value});
    }else{
    $('#link-open-bluetooth').onclick=()=>open('bluetooth');
    $('#link-bench-check').onchange=render;
    $('#link-meridian-recovery').onchange=render;
    $('#link-arm').onclick=()=>command('arm',{benchConfirm:'MOTORES EM BANCADA'});
    for(const button of document.querySelectorAll('[data-link-direction]'))button.onclick=()=>jog(button.dataset.linkDirection);
    $('#link-tracking').onclick=()=>command('tracking');$('#link-stop').onclick=()=>{intent++;command('stop');};
    $('#link-astronomy').onclick=async()=>{if(data?.benchArmed)await command('release');mountControlUI.open();};
    }
    render();refresh();
   });
 }
 $('#mount-link-button').addEventListener('click',()=>open('bluetooth'));
 $('#mount-button').addEventListener('click',event=>{event.preventDefault();event.stopImmediatePropagation();mountControlUI.open();},true);
 setInterval(()=>{if($('#link-status')&&!$('#utility-panel').hidden)refresh();},1500);
 function leave(){intent++;if(pending||switching||data?.benchArmed||['jog','tracking'].includes(data?.state))command('stop');}
 let panelWasOpen=false;
 const panelObserver=new MutationObserver(()=>{
  const isOpen=Boolean($('#link-status'))&&!$('#utility-panel').hidden;
  if(panelWasOpen&&!isOpen)leave();
  panelWasOpen=isOpen;
 });
 panelObserver.observe($('#utility-panel'),{attributes:true,attributeFilter:['hidden'],childList:true,subtree:true});
 window.addEventListener('pagehide',leave);document.addEventListener('visibilitychange',()=>{if(document.hidden)leave();});
 globalThis.mountLinkUI={open:()=>open('bluetooth'),openMotors:()=>open('motors'),refresh};
})();

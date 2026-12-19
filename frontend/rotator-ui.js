/* Physical OnStep rotator: gestures plan only; an explicit confirmation moves. */
'use strict';
(function(){
 let data=null,pending=false,reading=null,note='';
 const url=action=>new URL('/pwa/bridge/mount-link'+(action?'/'+action:''),location.href).href;
 const id=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('');
 const controls=document.createElement('div');controls.id='rotator-controls';
 controls.innerHTML='<label class="hint" style="display:flex;align-items:center;gap:6px"><input type="checkbox" id="rotator-free" style="width:18px;height:18px;flex:none"> Confirmo: rotacionador livre para movimentar.</label><button id="rotator-enable" type="button">Habilitar rotacionador</button><button id="rotator-stop" type="button">Parar rotacionador</button>';
 $('.rotation-actions').before(controls);
 const errors={'rotator-unavailable':'Rotacionador não disponível no driver OnStep.','rotator-not-armed':'Habilite o rotacionador primeiro.',
  'invalid-rotator-angle':'Ângulo fora dos limites de −90° a +90° ou dos limites do driver.',
  'rotator-timeout':'Tempo máximo atingido. Foi solicitada parada; confira o equipamento.',
  'motor-intent-expired':'O estado de controle mudou. Atualize e confirme novamente.',
  'mount-stop-unconfirmed':'Parada não confirmada. Confira o equipamento antes de prosseguir.',
  'equipment-operation-active':'Outra operação está usando os equipamentos.',
  'mount-link-busy':'Aguarde a operação atual; o botão de parada continua disponível.'};
 function render(){
  const r=data?.native?.rotator,connected=data?.native?.connected,supported=Boolean(r?.supported&&connected);
  const moving=data?.state==='rotator-rotate'||r?.state==='Busy',busy=pending||data?.state!=='idle';
  $('#reported-readout').textContent=Number.isFinite(r?.angle)?rotationDegrees(r.angle):'—';
  if(Number.isFinite(r?.angle)&&r.angle>=-90&&r.angle<=90)rotation.reportedAngle=r.angle;
  $('#fov-frame').setAttribute('aria-valuetext',rotationDegrees(rotation.desiredAngle)+' desejado; '+(Number.isFinite(r?.angle)?rotationDegrees(r.angle)+' informado':'sem leitura do rotacionador'));
  $('#rotator-enable').disabled=!supported||busy||!$('#rotator-free').checked;
  $('#rotator-stop').disabled=!connected;
  $('#rotation-confirm').disabled=!supported||!data?.rotatorEnabled||busy||Boolean(state.drag);
  $('#rotation-confirm').textContent=moving?'Rotacionando…':'Confirmar rotação';
  const reasons={'disconnected':'Conecte a OnStep em Bluetooth para consultar o rotacionador.',
   'initializing':'Aguarde a inicialização do driver OnStep.',
   'meridian-limit':'Limite de meridiano em RA/DEC; o rotacionador possui limites próprios.',
   'controller-error':'A OnStep informa um erro: '+(data?.native?.controllerError||'não identificado')+'. A rotação está bloqueada.',
   'not-advertised-or-incomplete':'A OnStep está conectada, mas o driver não anunciou um rotacionador com posição e limites válidos. Verifique a configuração do eixo 3 e sua porta na controladora.',
   'driver-alert':'O driver informa falha no rotacionador. Confira a controladora antes de tentar novamente.'};
  const commandFault=r?.command?.RESULT==='rejected'?(r.command.FIRMWARE_ERROR==='09'?'Rotacionador estacionado na OnStep. Liberação/referência requer confirmação; habilitar o botão não desestaciona o eixo.':'Último comando rejeitado: retorno '+r.command.TRANSPORT+'; código OnStep '+r.command.FIRMWARE_ERROR+'.'):'';
  if(!$('#framing-panel').hidden)$('#rotation-status').textContent=note||(moving?'Rotação em andamento.':commandFault||reasons[data?.native?.diagnostics?.rotatorReason]||(data?.rotatorEnabled?'Rotacionador habilitado. Girar o campo só planeja; confirme para mover.':supported?'Leitura real da OnStep. Habilite para movimentar.':'Conecte a OnStep em Bluetooth para usar o rotacionador.'));
 }
 async function refresh(){
  if(reading)return reading;
  reading=(async()=>{
   try{const response=await fetch(url(''),{cache:'no-store',signal:AbortSignal.timeout(5000)});if(!response.ok)throw Error();data=await response.json();}
   catch{data=null;note='Sem leitura do rotacionador. Nenhum comando de movimento será enviado.';}
   finally{render();}
  })();
  try{await reading;}finally{reading=null;}
 }
 async function command(action,extra={}){
  if(pending&&action!=='stop')return;
  pending=true;note='Enviando comando…';render();
  try{
   if(!data?.csrf)throw Error('Aguarde a leitura do rotacionador.');
   const response=await fetch(url(action),{method:'POST',headers:{'Content-Type':'application/json','X-Astroberry-CSRF':data.csrf},
    body:JSON.stringify({...extra,requestId:id()}),signal:AbortSignal.timeout(20000)});
   const result=await response.json();if(!response.ok)throw Error(errors[result.error]||result.error||'Comando não confirmado.');
   note=action==='rotator-rotate'?'Rotação solicitada; aguardando confirmação do driver.':action==='rotator-arm'?'Rotacionador habilitado.':'Parada confirmada.';
   if(reading)await reading;await refresh();
  }catch(e){note=e.message;}
  finally{pending=false;render();}
 }
 $('#rotator-free').onchange=render;
 $('#rotator-enable').onclick=()=>command('rotator-arm',{rotatorConfirm:'ROTACIONADOR LIVRE',epoch:data?.controlEpoch});
 $('#rotator-stop').onclick=()=>command('stop');
 $('#rotation-confirm').addEventListener('click',()=>command('rotator-rotate',{angle:rotation.desiredAngle,epoch:data?.controlEpoch}));
 function leave(){if(pending||data?.rotatorEnabled||data?.state==='rotator-rotate')command('stop');}
 $('#rotation-cancel').addEventListener('click',leave);$('#framing-close').addEventListener('click',leave);
 document.addEventListener('visibilitychange',()=>{if(document.hidden)leave();});window.addEventListener('pagehide',leave);
 setInterval(()=>{if(!document.hidden&&(!$('#framing-panel').hidden||data?.state==='rotator-rotate')){note='';refresh();}},1000);
 globalThis.rotatorUI={render,refresh};document.addEventListener('DOMContentLoaded',()=>{render();refresh();});
})();

/* Existing real Ekos profiles. No automatic driver start, simulator or RPC. */
'use strict';
(function(){
 const attachMessages={'shared-profile-attach-only':'Este perfil apenas anexa a montagem ja conectada. Nao reconecta dispositivos automaticamente.','connect-one-shared-mount-first':'Conecte uma montagem OnStep no servidor INDI existente antes de anexar.','mount-tracking-active':'Desligue o tracking antes de anexar a sessao.','mount-operation-active':'A montagem esta ocupada; nenhuma conexao foi alterada.','unsupported-shared-mount':'Este modo aceita somente a montagem OnStep existente.'};
 let data=null,pending=false,loading=false,timer=null;
 const messages={'simulator-not-allowed':'Perfil ou dispositivo de simulação bloqueado.',
  'ekos-start-failed':'O Ekos não iniciou. Confira os equipamentos do perfil.',
  'indi-server-already-running':'Já existe um servidor INDI na porta 7624. Confira o Web Manager antes de iniciar outro.',
  'disable-equipment-first':'Conclua operações e desabilite câmera e montagem antes de encerrar a sessão.',
  'some-devices-not-connected':'Confira os dispositivos pendentes no diagnóstico.',
  'equipment-connection-timeout':'Tempo de conexão excedido. Nenhum comando foi repetido.',
  'session-not-owned':'Esta sessão não foi iniciada pela ponte atual; controle preservado no Ekos.',
  'ekos-already-active':'Ekos já está ativo. Não foi substituído o perfil em uso.',
  'session-wait-cancelled':'Espera cancelada. Os drivers já iniciados não são encerrados automaticamente.',
  'park-mount-first':'Estacione a montagem antes de desconectar.',
  'profile-scripts-not-supported':'Perfil com scripts não suportado.',
  'remote-drivers-not-supported':'Perfil com drivers remotos não suportado nesta conexão.',
  'equipment-operation-active':'Outra operação de equipamentos está em andamento.'};
 Object.assign(messages,{'shared-profile-not-camera-only':'No servidor existente, use perfil somente de câmera, porta 7624 e Auto Connect desligado.',
  'shared-server-stop-not-supported':'Servidor compartilhado preservado; não é permitido desconectar todos os dispositivos por este painel.',
  'indi-server-unavailable':'O servidor INDI local existente não está disponível.',
  'select-one-camera':'O perfil precisa corresponder a uma única câmera anunciada pelo driver.'});
 Object.assign(messages,attachMessages);
 Object.assign(messages,{'capture-train-unavailable':'Configure o trem óptico principal da câmera no Ekos antes de conectar por este perfil.',
  'camera-only-train-required':'Este perfil precisa de um trem óptico somente de câmera, sem acessórios conectados.'});
 async function request(action,body){
  const url=new URL('bridge/session'+(action?'/'+action:''),location.href);
  if(url.origin!==location.origin||!url.pathname.startsWith('/pwa/bridge/session'))throw Error('Endereço inválido.');
  const options={method:body?'POST':'GET',cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(15000),headers:{Accept:'application/json'}};
  if(body){options.headers['Content-Type']='application/json';options.headers['X-Astroberry-CSRF']=data?.csrf||'';options.body=JSON.stringify({...body,requestId:Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('')});}
  const r=await fetch(url,options),value=await r.json();if(!r.ok)throw Error(messages[value.error]||'Operação não confirmada. Confira o Ekos antes de repetir.');return value;
 }
 async function refresh(){
  if(loading)return;loading=true;
  try{
   const [value,focus]=await Promise.all([request(''),fetch('/pwa/bridge/focus',{cache:'no-store',signal:AbortSignal.timeout(3500)}).then(r=>r.ok?r.json():null).catch(()=>null)]);
   if(value.schemaVersion!==1||value.source!=='ekos-session'||value.realOnly!==true||!Array.isArray(value.profiles))throw Error('Resposta de conexão inválida.');
   value.profiles=value.profiles.filter(p=>p.reason!=='simulator-not-allowed');
   value.focusReady=focus?.source==='ekos-focus'&&focus.simulated===false&&!focus.connectionError&&focus.hardware?.micronsPerStep>0;
   value.focusReadOnly=value.focusReady&&Boolean(focus.trainError&&!focus.hardware.directManual);
   data=value;render();
  }
  catch(error){if($('#session-status'))$('#session-status').textContent=error.message;}
  finally{loading=false;}
 }
 async function command(action,body={}){
  if(pending)return;pending=true;render();
  try{await request(action,body);}catch(error){toast(error.message,'CONEXÃO EKOS');}
  finally{while(loading)await new Promise(r=>setTimeout(r,50));await refresh();pending=false;render();}
 }
 function render(){
  if(!$('#session-status'))return;
  const select=$('#session-profile'),selected=select.value;
  select.replaceChildren();
  for(const p of data?.profiles||[]){const o=document.createElement('option');o.value=p.name;o.textContent=p.name+(p.eligible?'':' · bloqueado');o.disabled=!p.eligible;select.append(o);}
  if([...select.options].some(o=>o.value===selected&&!o.disabled))select.value=selected;
  else select.value=(data?.profiles||[]).find(p=>p.eligible&&p.name===data.selectedProfile)?.name||(data?.profiles||[]).find(p=>p.eligible&&p.serverMode==='existing')?.name||(data?.profiles||[]).find(p=>p.eligible)?.name||'';
  const camera=globalThis.cameraControl;
  const status=$('#session-status');
  status.textContent=!data?'Consultando perfis no Pi…':data.error?messages[data.error]||data.error:data.state==='connecting'?'Conectando…':'Ekos '+(['inativo','iniciando','ativo','em erro'][data.ekosStatus]||'indisponível');
  if(data&&data.state!=='connecting'){
   const online=[camera?.data?.ready&&!camera.failure&&'Câmera',globalThis.mountControlUI?.connected&&'OnStep',data.focusReady&&(data.focusReadOnly?'Foco (só leitura)':'Foco')].filter(Boolean);
   if(data.ekosStatus===2&&data.selectedProfile)status.textContent+=' · '+data.selectedProfile;
   const details=document.createElement('div');
   details.textContent=online.length?'Disponíveis · '+online.join(' · '):'Aguardando equipamentos';
   if(data.indiStatus===3)details.textContent+=' · Verifique o diagnóstico INDI';
   status.append(details);
  }
  const profile=(data?.profiles||[]).find(p=>p.name===select.value),existing=profile?.serverMode==='existing';
  const change=data?.ekosStatus===2&&existing&&profile.name!==data.selectedProfile;
  $('#session-start').textContent=change?'Preparar troca de perfil':data?.ekosStatus===2?(profile?.name===data.selectedProfile?'Perfil em uso':'Confira o servidor INDI'):profile?.attachOnly?'Iniciar perfil com OnStep':'Iniciar e conectar perfil';
  $('#session-start').onclick=()=>change?nativeProfilesUI.prepare(profile.name):command('start',{profile:select.value});
  $('#session-conflict').hidden=!data?.serverConflict||existing;
  $('#session-start').disabled=pending||!select.value||(!change&&data?.ekosStatus!==0)||(data?.serverConflict&&!existing)||data?.state==='connecting';
  const individual=data?.ekosStatus===2&&(!data.owned||data.sharedServer);
  const cameraReady=individual&&camera?.data?.ready&&!camera.failure;
  $('#session-connect').textContent=cameraReady?'Câmera conectada':individual?'Conectar câmera do perfil ativo':'Conectar dispositivos do perfil';
  $('#session-connect').disabled=pending||cameraReady||data?.state==='connecting'||(individual?Boolean(camera?.data?.armed||camera?.data?.live?.owned||camera?.busy):!data?.owned||data?.attachOnly);
  $('#session-connect').onclick=()=>command('connect',individual?{cameraOnly:true}:{});
  $('#session-stop').disabled=pending||!data?.owned||data?.sharedServer||data?.state==='connecting';
  $('#session-cancel').disabled=pending||data?.state!=='connecting';
  $('#session-drivers').textContent=(profile?.drivers.map(d=>d.label).join(' · ')||'Nenhum perfil disponível.')+(profile?.attachOnly&&!globalThis.mountControlUI?.connected?' · Conecte a OnStep por Bluetooth.':'');
  const blocked=(data?.profiles||[]).filter(p=>!p.eligible);$('#session-blocked').textContent=blocked.map(p=>p.name+': '+(messages[p.reason]||p.reason)).join(' / ');
 }
 function open(preferred){
  data=null;
  utility('Conectar equipamentos · Ekos',
   '<p id="session-status" role="status"></p><label>Perfil nativo do KStars<select id="session-profile"></select></label><p id="session-drivers" class="hint"></p><p id="session-blocked" class="hint"></p>'+
   '<p id="session-conflict" class="profile-notice" hidden>Já existe uma sessão INDI ativa. Revise a conexão no Web Manager.</p>'+
   '<button id="session-start" class="green">Iniciar e conectar perfil</button><button id="session-connect">Conectar dispositivos do perfil</button><button id="session-cancel">Cancelar espera</button><button id="session-stop">Desconectar e encerrar sessão própria</button>'+
   '<button id="session-edit">Gerenciar perfis do Ekos</button><button id="session-camera">Câmera</button><button id="session-mount">Montagem</button><button id="session-diagnostic">Diagnóstico</button><a id="session-manager" target="_blank" rel="noopener noreferrer">INDI Web Manager</a>',()=>{
    $('#utility-panel').classList.add('capture-panel');
    $('#session-start').onclick=()=>command('start',{profile:$('#session-profile').value});$('#session-stop').onclick=()=>command('stop');$('#session-cancel').onclick=()=>command('cancel');
    $('#session-profile').onchange=()=>render();
    $('#session-edit').onclick=()=>nativeProfilesUI.open($('#session-profile').value);
    $('#session-camera').onclick=()=>cameraControl.open();$('#session-mount').onclick=()=>mountControlUI.open();$('#session-diagnostic').onclick=()=>openEkosStatus();
    const manager=new URL(location.origin);manager.port='8624';manager.pathname='/';$('#session-manager').href=manager.href;
    render();refresh().then(()=>{
     if(typeof preferred==='string'&&$('#session-profile')&&data?.profiles.some(p=>p.name===preferred&&p.eligible)){
      $('#session-profile').value=preferred;render();
     }
    });
   });
  if(!timer)timer=setInterval(()=>{if(data?.state==='connecting'||$('#session-status')&&!$('#utility-panel').hidden)refresh();},2000);
 }
 globalThis.ekosSessionUI={open,get active(){return data?.state==='connecting';}};
})();

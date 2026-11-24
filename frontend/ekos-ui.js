/* Telemetria separada do MockBridge; apenas GET local, sem comandos. */
'use strict';
function ekosSnapshot(data,now=Date.now()){
 if(!data||data.schemaVersion!==1||data.source!=='ekos-dbus'||data.readOnly!==true||data.commandsEnabled!==false)throw Error('Formato de telemetria inválido.');
 if(!Number.isFinite(data.observedAt)||now-data.observedAt>30000||data.observedAt-now>10000)throw Error('Leitura desatualizada ou relógios divergentes.');
 if(!data.kstars||![true,false,null].includes(data.kstars.available)||!data.ekos||!data.devices||typeof data.devices.known!=='boolean'||!Array.isArray(data.devices.names)||data.devices.names.length>64||!data.devices.names.every(n=>typeof n==='string'&&n.length>0&&n.length<=96&&!/[\x00-\x1f]/.test(n)))throw Error('Dados de equipamentos inválidos.');
 const valid=n=>n===null||Number.isInteger(n)&&n>=0&&n<=64;
 if(!valid(data.ekos.status)||!valid(data.ekos.indiStatus)||!data.modules||!['Capture','Mount','Focus','Align','Guide'].every(m=>valid(data.modules[m])))throw Error('Estados de módulos inválidos.');
 return data;
}
function openEkosStatus(){
 let request=null,timer=null,generation=0;
 utility('Conexão · leitura do Pi','<p><strong>EKOS · SOMENTE LEITURA</strong></p><p class="hint">Consulta ao KStars no Pi. Dispositivos informados podem ser simuladores. Os comandos da PWA continuam em SIMULAÇÃO.</p><p id="ekos-summary" role="status">Consultando…</p><div id="ekos-values"></div><button id="ekos-refresh">Atualizar leitura</button><p class="hint">Nenhuma conexão de equipamento, captura ou movimento é iniciado por este painel.</p>',()=>{
  const summary=$('#ekos-summary'),values=$('#ekos-values');
  const active=()=>summary.isConnected&&!$('#utility-panel').hidden;
  const clear=()=>{request?.abort();clearTimeout(timer);};
  const row=(label,value)=>{const p=document.createElement('p');p.textContent=label+': '+value;values.append(p);};
  async function refresh(){
   clear();if(!active())return;
   const id=++generation,controller=new AbortController();
   values.replaceChildren();summary.textContent='Consultando…';request=controller;
   const timeout=setTimeout(()=>controller.abort(),4000);
   try{
    const url=new URL('telemetry/ekos.json',document.baseURI);
    if(url.origin!==location.origin||!url.pathname.startsWith('/pwa/'))throw Error('Telemetria disponível somente na publicação /pwa/ do Pi.');
    const response=await fetch(url,{method:'GET',cache:'no-store',signal:controller.signal,redirect:'error'});
    if(!response.ok)throw Error('Coletor de leitura indisponível.');
    const data=ekosSnapshot(await response.json());if(!active()||id!==generation)return;
    summary.textContent=data.kstars.available===true?'KStars disponível no Pi':data.kstars.available===false?'KStars não está em execução':'D-Bus não acessível';
    const label=n=>n===null?'Indisponível':['Inativo','Pendente','Conectado','Erro'][n]??('Código '+n);
    row('Ekos',label(data.ekos.status));row('INDI pelo Ekos',label(data.ekos.indiStatus));
    row('Dispositivos',data.devices.known?(data.devices.names.join(', ')||'Nenhum informado'):'Indisponíveis');
    for(const [key,name] of [['Capture','Captura'],['Mount','Montagem'],['Focus','Foco'],['Align','Alinhamento'],['Guide','Guiagem']])row(name,data.modules[key]===null?'Módulo indisponível':'Estado '+data.modules[key]);
    row('Leitura',new Date(data.observedAt).toLocaleTimeString('pt-BR'));
   }catch(error){if(active()&&id===generation){values.replaceChildren();summary.textContent=error.name==='AbortError'?'Leitura interrompida ou sem resposta.':error.message;}}
   finally{clearTimeout(timeout);if(active()&&id===generation)timer=setTimeout(refresh,5000);}
  }
  $('#ekos-refresh').addEventListener('click',refresh);
  const observer=new MutationObserver(()=>{if(!active()){clear();observer.disconnect();}});
  observer.observe($('#utility-panel'),{attributes:true,attributeFilter:['hidden']});observer.observe($('#utility-body'),{childList:true});
  refresh();
 });
}

/* Telemetria separada do MockBridge; apenas GET local, sem comandos. */
'use strict';
const EKOS_FIELDS={connected:['Conexão','boolean'],raHoursEOD:['AR informada · EOD/h',0,24],decDegreesEOD:['DEC informada · EOD/°',-90,90],tracking:['Rastreamento','boolean'],parked:['Estacionada','boolean'],sensorWidthPx:['Sensor · largura/px',1,200000],sensorHeightPx:['Sensor · altura/px',1,200000],pixelWidthUm:['Pixel · largura/µm',.01,1000],pixelHeightUm:['Pixel · altura/µm',.01,1000],bitDepth:['Profundidade/bits',1,64],exposureSeconds:['Exposição informada/s',0,86400],focusPosition:['Foco absoluto/passos',0,1e12],rotatorAngle:['Ângulo informado/°',-360,360]};
const ekosText=value=>typeof value==='string'&&value.length>0&&value.length<=96&&!/[\x00-\x1f]/.test(value);
function ekosSnapshot(data,now=Date.now()){
 if(!data||data.schemaVersion!==1||data.source!=='ekos-dbus'||data.readOnly!==true||data.commandsEnabled!==false)throw Error('Formato de telemetria inválido.');
 if(!Number.isFinite(data.observedAt)||now-data.observedAt>30000||data.observedAt-now>10000)throw Error('Leitura desatualizada ou relógios divergentes.');
 if(!data.kstars||![true,false,null].includes(data.kstars.available)||!data.ekos||!data.devices||typeof data.devices.known!=='boolean'||!Array.isArray(data.devices.names)||data.devices.names.length>64||!data.devices.names.every(n=>typeof n==='string'&&n.length>0&&n.length<=96&&!/[\x00-\x1f]/.test(n)))throw Error('Dados de equipamentos inválidos.');
 const valid=n=>n===null||Number.isInteger(n)&&n>=0&&n<=64;
 if(!valid(data.ekos.status)||!valid(data.ekos.indiStatus)||!data.modules||!['Capture','Mount','Focus','Align','Guide'].every(m=>valid(data.modules[m])))throw Error('Estados de módulos inválidos.');
 if(data.configuration!==undefined){const c=data.configuration;if(!c||!(c.version===null||typeof c.version==='string'&&/^[0-9][0-9A-Za-z.+~-]{0,39}$/.test(c.version))||!(c.profileNames===null||Array.isArray(c.profileNames)&&c.profileNames.length<=64&&c.profileNames.every(ekosText))||!valid(c.schedulerStatus)||!(c.schedulerProfile===null||ekosText(c.schedulerProfile)))throw Error('Configuração observada inválida.');}
 if(data.equipment!==undefined){
  if(!Array.isArray(data.equipment)||data.equipment.length>8||new Set(data.equipment.map(e=>e?.name)).size!==data.equipment.length)throw Error('Inventário observado inválido.');
  for(const e of data.equipment){if(!e||!ekosText(e.name)||!data.devices.names.includes(e.name)||typeof e.propertiesKnown!=='boolean'||!Array.isArray(e.fields)||e.fields.length>Object.keys(EKOS_FIELDS).length||!e.fields.every(f=>Object.hasOwn(EKOS_FIELDS,f))||!e.values)throw Error('Propriedades observadas inválidas.');
   for(const [key,[,lo,hi]] of Object.entries(EKOS_FIELDS)){const v=e.values[key];if(v!==null&&(lo==='boolean'?typeof v!=='boolean':typeof v!=='number'||!Number.isFinite(v)||v<lo||v>hi))throw Error('Valor observado inválido.');}
  }
 }
 if(data.capture!==undefined){const c=data.capture,int=(v,lo,hi)=>v===null||Number.isInteger(v)&&v>=lo&&v<=hi,num=(v,lo,hi)=>v===null||typeof v==='number'&&Number.isFinite(v)&&v>=lo&&v<=hi;
  if(!c||typeof c.available!=='boolean'||![null,true,false].includes(c.consistent)||!int(c.jobCount,0,10000)||!(c.queueState===null||['Invalid','Idle','Complete','Aborted','Suspended','Error','Running','Paused','Waiting'].includes(c.queueState)))throw Error('Fila observada inválida.');
  const j=c.activeJob;if(j!==null&&(!j||!c.available||c.consistent!==true||!Number.isInteger(j.id)||j.id<0||c.jobCount===null||j.id>=c.jobCount||!int(j.total,1,1000000)||!int(j.completed,0,1000000)||(j.total===null)!==(j.completed===null)||j.total!==null&&j.completed!==null&&j.completed>j.total||!num(j.exposureSeconds,0,86400)||!num(j.remainingSeconds,0,86400)||j.remainingSeconds!==null&&(j.exposureSeconds===null||j.remainingSeconds>j.exposureSeconds)||!num(j.exposurePercent,0,100)))throw Error('Progresso observado inválido.');
  if(j&&j.exposurePercent!==null&&(!(j.exposureSeconds>0)||j.remainingSeconds===null||Math.abs(j.exposurePercent-100*(1-j.remainingSeconds/j.exposureSeconds))>1e-6))throw Error('Percentual observado inconsistente.');
 }
 return data;
}
function ekosResponseSnapshot(data,dateHeader,elapsed){
 const serverTime=Date.parse(dateHeader);
 if(!Number.isFinite(serverTime)||!Number.isFinite(elapsed)||elapsed<0||elapsed>4000)throw Error('Horário da leitura indisponível.');
 return ekosSnapshot(data,serverTime+elapsed);
}
function openEkosStatus(){
 let request=null,timer=null,generation=0;const expanded=new Set();
 utility('Conexão · leitura do Pi','<p><strong>EKOS · SOMENTE LEITURA</strong></p><p class="hint">Consulta ao KStars no Pi. Comandos reais exigem habilitação nos painéis de equipamentos. Perfis com simuladores não são aceitos para controle.</p><p id="ekos-summary" role="status">Consultando…</p><div id="ekos-values"></div><button id="ekos-refresh">Atualizar leitura</button><p class="hint">Nenhuma conexão de equipamento, captura ou movimento é iniciado por este painel.</p>',()=>{
  const summary=$('#ekos-summary'),values=$('#ekos-values');
  const active=()=>summary.isConnected&&!$('#utility-panel').hidden;
  const clear=()=>{request?.abort();clearTimeout(timer);};
  const row=(label,value,parent=values)=>{const p=document.createElement('p');p.textContent=label+': '+value;parent.append(p);};
  const group=(key,label)=>{const d=document.createElement('details'),s=document.createElement('summary');s.textContent=label;d.append(s);d.open=expanded.has(key);d.addEventListener('toggle',()=>d.open?expanded.add(key):expanded.delete(key));values.append(d);return d;};
  async function refresh(){
   clear();if(!active())return;
   const id=++generation,controller=new AbortController();
   values.replaceChildren();summary.textContent='Consultando…';request=controller;
   const timeout=setTimeout(()=>controller.abort(),4000);
   try{
    const url=new URL('telemetry/ekos.json',document.baseURI);
    if(url.origin!==location.origin||!url.pathname.startsWith('/pwa/'))throw Error('Telemetria disponível somente na publicação /pwa/ do Pi.');
    const started=performance.now();
    const response=await fetch(url,{method:'GET',cache:'no-store',signal:controller.signal,redirect:'error'});
    if(!response.ok)throw Error('Coletor de leitura indisponível.');
    const data=ekosResponseSnapshot(await response.json(),response.headers.get('Date'),performance.now()-started);if(!active()||id!==generation)return;
    summary.textContent=data.kstars.available===true?'KStars disponível no Pi':data.kstars.available===false?'KStars não está em execução':'D-Bus não acessível';
    const label=n=>n===null?'Indisponível':['Inativo','Pendente','Conectado','Erro'][n]??('Código '+n);
    row('Ekos',label(data.ekos.status));row('INDI pelo Ekos',label(data.ekos.indiStatus));
    row('Dispositivos',data.devices.known?(data.devices.names.join(', ')||'Nenhum informado'):'Indisponíveis');
    for(const [key,name] of [['Capture','Captura'],['Mount','Montagem'],['Focus','Foco'],['Align','Alinhamento'],['Guide','Guiagem']])row(name,data.modules[key]===null?'Módulo indisponível':'Estado '+data.modules[key]);
    if(data.configuration){const c=data.configuration,g=group('config','KStars e perfis do Ekos');row('Versão',c.version??'Indisponível',g);row('Perfis no Ekos',c.profileNames===null?'Indisponíveis':c.profileNames.join(', ')||'Nenhum',g);row('Perfil do agendador',c.schedulerProfile??'Indisponível',g);row('Agendador',c.schedulerStatus===null?'Indisponível':'Estado '+c.schedulerStatus,g);}
    for(const e of data.equipment||[]){const g=group('device:'+e.name,e.name+' · leitura do driver');if(!e.propertiesKnown){row('Propriedades','Indisponíveis',g);continue;}if(!e.fields.length)row('Propriedades','Nenhuma leitura compatível informada',g);for(const field of e.fields){const v=e.values[field];row(EKOS_FIELDS[field][0],v===null?'Indisponível':typeof v==='boolean'?(v?'Sim':'Não'):v.toLocaleString('pt-BR',{maximumFractionDigits:6}),g);}
     try{AstroProfiles.fromObservedCamera(profiles.active(),e);const button=document.createElement('button');button.type='button';button.textContent='Revisar câmera em novo perfil';button.addEventListener('click',()=>{try{ekosSnapshot(data);openObservedProfile(AstroProfiles.fromObservedCamera(profiles.active(),e));}catch(error){toast(error.message);}});g.append(button);}catch{}
    }
    if(data.equipmentTruncated)row('Inventário','Detalhes limitados aos primeiros oito dispositivos');
    if(data.collectionComplete===false)row('Consulta','Parcial; algumas leituras não ficaram disponíveis a tempo');
    if(data.capture){const c=data.capture,g=group('capture','Fila no Ekos · somente leitura');if(!c.available)row('Leitura','Aguardando Ekos pronto e câmera conectada',g);else{
     const states={Invalid:'Indefinida',Idle:'Ociosa',Complete:'Concluída',Aborted:'Interrompida',Suspended:'Suspensa',Error:'Erro',Running:'Em andamento',Paused:'Pausada',Waiting:'Aguardando'};
     row('Fila',states[c.queueState]??'Indisponível',g);row('Trabalhos',c.jobCount??'Indisponível',g);
     if(c.consistent===false)row('Trabalho ativo','Leitura incompleta ou fila alterada durante a consulta',g);
     else if(c.activeJob){const j=c.activeJob;row('Trabalho',j.id+1,g);row('Frames',j.completed===null||j.total===null?'Indisponíveis':j.completed+'/'+j.total,g);row('Exposição/s',j.exposureSeconds??'Indisponível',g);row('Restante/s',j.remainingSeconds??'Indisponível',g);row('Exposição observada',j.exposurePercent===null?'Indisponível':j.exposurePercent.toFixed(1)+'%',g);}
     else row('Trabalho ativo','Nenhum',g);
    }}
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

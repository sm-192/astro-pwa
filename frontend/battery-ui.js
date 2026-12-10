/* System battery via the optional local Power Control service, never phone API. */
'use strict';
(function(){
 let data=null,busy=false,pending=false,shutdownRequested=false,warned=null,timer;
 const phases={idle:'Funcionamento normal',blocked:'Desligamento real bloqueado na configuracao',preparing:'Preparando desligamento seguro',quiesced:'Operacoes encerradas','poweroff-requested':'Linux encerrando; aguarde a conclusao',simulated:'SIMULACAO concluida: nenhum desligamento real',failed:'Falha no desligamento; confira o diagnostico',unavailable:'Servico indisponivel'};
 function render(){
  const b=$('#battery-button'),known=Boolean(data?.connected&&data?.battery),battery=known?data.battery:{};
  const style=AstroPower.presentation({percent:known?battery.percent:null,simulated:data?.simulated});
  $('#battery-percent').textContent=style.label+(known?' '+battery.voltage.toFixed(2)+'V':'');
  $('#battery-fill').setAttribute('width',String(style.width));$('#battery-bolt').hidden=true;
  b.style.setProperty('--battery-color',style.color);b.classList.toggle('battery-critical',style.critical);
  if(b.querySelector('small'))b.querySelector('small').textContent=data?.simulated?'SIM':'';
  b.title=(data?.simulated?'SIMULACAO | ':'')+(known?'Bateria estimada '+style.label+' | '+battery.voltage.toFixed(2)+' V':'Placa de energia desconectada/indisponivel');b.setAttribute('aria-label',b.title);
  const liveShutdown=!data?.simulated&&['preparing','quiesced','poweroff-requested'].includes(data?.phase);
  if(liveShutdown&&!shutdownRequested){shutdownRequested=true;toast('Desligamento seguro em andamento. Novas operacoes bloqueadas.','ENERGIA');}
  if(shutdownRequested){$('#battery-percent').textContent='Desligando...';b.title='Desligamento em andamento; aguarde e confirme fisicamente o encerramento.';b.setAttribute('aria-label',b.title);}
  if(known&&['low','critical'].includes(battery.state)&&warned!==battery.state){warned=battery.state;toast((data.simulated?'SIMULACAO: ':'')+'Bateria '+(battery.state==='critical'?'critica':'baixa')+' | '+battery.voltage.toFixed(2)+' V','ENERGIA');}
  if(known&&battery.state==='normal')warned=null;
  if($('#power-status')){
   $('#power-status').textContent=(data?.simulated?'SIMULACAO | ':'')+(phases[data?.phase]||'Estado indisponivel')+(shutdownRequested&&!data?.available?' | Conexao encerrada durante desligamento; confirme fisicamente o fim do processo.':'');
   $('#power-connection').textContent=data?.available?(data.boardEnabled===false?'Placa Power Control desabilitada. O botao encerra o Linux; nao corta a alimentacao.':data.connected?'Placa: comunicacao valida':'Placa: desconectada; aguardando recuperacao'):'Servico de energia indisponivel; PWA continua funcionando.';
   $('#power-battery').textContent=known?battery.voltage.toFixed(3)+' V | media calculada: '+battery.averageCellVoltage.toFixed(3)+' V/celula | carga estimada '+style.label:'Tensao e carga desconhecidas.';
   const gps=data?.indicators?.gpsFix,mount=data?.indicators?.mount;
   $('#power-indicators').textContent='Indicadores solicitados: GPS '+(gps===3?'3D':gps===2?'2D':'sem fix')+' | montagem '+(mount===2?'GoTo':mount===1?'tracking':'parada/indisponivel')+'.';
   $('#power-last').textContent=data?.lastValidAt?'Ultima leitura valida: '+new Date(data.lastValidAt*1000).toLocaleString():'Sem leitura valida.';
   $('#power-shutdown').disabled=pending||!data?.available||(!data?.simulated&&!data?.realShutdownEnabled)||(!data?.simulated&&shutdownRequested);
   $('#power-shutdown').textContent=data?.simulated?'Simular desligamento':'Desligar sistema';
  }
 }
 async function refresh(){
  if(busy||document.hidden)return;busy=true;
  try{const r=await fetch('/pwa/bridge/power/status',{cache:'no-store',signal:AbortSignal.timeout(4000)});if(!r.ok)throw Error();const v=await r.json();if(v.schemaVersion!==1||v.source!=='astro-power')throw Error();data=v;}
  catch{data={available:false,connected:false,battery:null,phase:'unavailable'};}
  finally{busy=false;render();}
 }
 async function shutdown(){
  if(pending||$('#power-confirm').value!=='DESLIGAR'){toast('Digite DESLIGAR para confirmar.','ENERGIA');return;}
  if(!confirm(data?.simulated?'Executar somente a simulacao? O Pi continuara ligado.':'Desligar o sistema e encerrar as operacoes em andamento?'))return;
  pending=true;render();
  try{
   const session=await fetch('/pwa/bridge/session',{cache:'no-store'});if(!session.ok)throw Error('Sessao indisponivel.');const auth=await session.json();
   const requestId=Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');
   const r=await fetch('/pwa/bridge/power/shutdown',{method:'POST',headers:{'Content-Type':'application/json','X-Astroberry-CSRF':auth.csrf},body:JSON.stringify({requestId,confirm:'DESLIGAR'}),signal:AbortSignal.timeout(6000)});
   const result=await r.json();if(!r.ok||!result.accepted)throw Error('Desligamento nao autorizado ou servico indisponivel.');
   shutdownRequested=!result.simulated;toast(result.simulated?'SIMULACAO: o Pi continua ligado.':'Desligamento solicitado. Aguarde o encerramento.','ENERGIA');
  }catch(e){toast(e.message,'ENERGIA');}finally{pending=false;refresh();render();}
 }
 function open(){
  utility('Energia do sistema','<p id="power-status" role="status"></p><p id="power-connection"></p><p id="power-battery"></p><p class="hint">Percentual estimado pela curva de tensao 3S, sujeito a carga e quimica. A media por celula e calculada; nao mede cada celula. Sem estimativa de autonomia.</p><p id="power-indicators" class="hint"></p><p id="power-last" class="hint"></p><label>Confirmacao de desligamento<input id="power-confirm" autocomplete="off" placeholder="Digite DESLIGAR"></label><button id="power-shutdown">Desligar sistema</button><p class="hint">O corte fisico nao e acessivel pela PWA. Modo simulado nunca desliga o Pi nem envia comandos reais.</p>',()=>{$('#power-shutdown').addEventListener('click',shutdown);render();refresh();});
 }
 $('#battery-button').addEventListener('click',open);
 $('#system-power-button')?.addEventListener('click',open);
 document.addEventListener('visibilitychange',()=>{clearInterval(timer);if(!document.hidden){refresh();timer=setInterval(refresh,2000);}});
 globalThis.powerControl={open,get snapshot(){return data;}};
 render();refresh();timer=setInterval(refresh,2000);
})();

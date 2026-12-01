/* Time travel is local visualization; the real GPS context stays untouched. */
'use strict';
function skyTimeObserver(){return typeof skyObserver!=='undefined'?skyObserver.snapshot():null;}
function renderSkyTime(){
 const time=skyVisualClock.snapshot(skyTimeObserver()),button=$('#sky-time');
 button.classList.toggle('selected',time.simulated);button.textContent=time.simulated?'TEMPO SIMULADO':'Data/hora';
 button.setAttribute('aria-pressed',String(time.simulated));
 const label=$('#sky-time-status');
 if(label)label.textContent=(time.simulated?'TEMPO SIMULADO':'TEMPO ATUAL')+' | '+new Date(time.utc).toISOString().replace('T',' ').slice(0,19)+' UTC | '+time.rate+'x';
 if(time.utc<Date.UTC(1900,0,1)||time.utc>=Date.UTC(2101,0,1)){skyVisualClock.set(Math.max(Date.UTC(1900,0,1),Math.min(Date.UTC(2101,0,1)-1000,time.utc)),0);}
}
function openSkyTime(){
 utility('Data e hora do ceu','<p class="hint">Planejamento visual, sem alterar GPS, KStars, relogio do Pi ou equipamentos. Data digitada no fuso local do navegador; leitura abaixo em UTC.</p><label>Data e hora local<input id="sky-time-date" type="datetime-local" min="1900-01-01T00:00" max="2100-12-31T23:59" step="1"></label><button id="sky-time-apply">Aplicar data (pausado)</button><label>Velocidade<select id="sky-time-rate"><option value="-86400">Voltar 1 dia/s</option><option value="-3600">Voltar 1 hora/s</option><option value="-60">Voltar 1 minuto/s</option><option value="-1">Voltar 1x</option><option value="0">Pausado</option><option value="1">Avancar 1x</option><option value="60">Avancar 1 minuto/s</option><option value="3600">Avancar 1 hora/s</option><option value="86400">Avancar 1 dia/s</option></select></label><button id="sky-time-prev">-1 dia</button><button id="sky-time-next">+1 dia</button><button id="sky-time-now" class="green">Voltar ao horario atual GPS</button><p id="sky-time-status" role="status"></p><p class="hint">O modo de planejamento termina ao recarregar a pagina. Sem GPS valido, o horario atual usa a referencia disponivel do Pi/navegador. As camadas visuais continuam salvas.</p>',()=>{
  const field=$('#sky-time-date'),rate=$('#sky-time-rate');
  function fill(){const t=skyVisualClock.snapshot(skyTimeObserver());const d=new Date(t.utc);field.value=new Date(t.utc-d.getTimezoneOffset()*60000).toISOString().slice(0,19);rate.value=String(t.rate);renderSkyTime();}
  function change(action){try{action();fill();requestSkyDraw();}catch(e){toast(e.message);}}
  $('#sky-time-apply').addEventListener('click',()=>change(()=>skyVisualClock.set(new Date(field.value).getTime(),0)));
  rate.addEventListener('change',()=>change(()=>skyVisualClock.speed(Number(rate.value),skyTimeObserver())));
  for(const [id,delta] of [['#sky-time-prev',-86400000],['#sky-time-next',86400000]])$(id).addEventListener('click',()=>change(()=>skyVisualClock.set(skyVisualClock.snapshot(skyTimeObserver()).utc+delta,0)));
  $('#sky-time-now').addEventListener('click',()=>change(()=>skyVisualClock.reset()));fill();
 });
}
$('#sky-time').addEventListener('click',openSkyTime);
setInterval(()=>{if(document.hidden)return;renderSkyTime();if(planetariumState.active&&stellariumState.active)requestSkyDraw();},100);
renderSkyTime();

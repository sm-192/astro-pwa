/* Real satellite counts only. Unknown is never rendered as zero. */
'use strict';
(()=>{
 const button=document.querySelector('#gps-button'),counter=document.querySelector('#gps-count');
 if(!button||!counter)return;
 const labels={'awaiting-authorization':'Aguardando autorização para ler o GPS','unavailable':'GPS indisponível','no-data':'GPS sem dados recentes','multiple-receivers':'Mais de um receptor GPS: seleção necessária','searching':'Buscando posição','fix':'Posição válida'};
 let latest=null,busy=false,timer,clockAnchor=null;
 const clockElement=document.querySelector('#gps-clock');
 const monotonic=()=>typeof performance!=='undefined'?performance.now():Date.now();
 let clockZone=Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC';
 try{const saved=localStorage.getItem('astroberry.gpsClockZone.v1');if(saved){new Intl.DateTimeFormat('pt-BR',{timeZone:saved});clockZone=saved;}}catch{}
 function renderClock(){
  if(!clockElement)return;
  const age=clockAnchor?monotonic()-clockAnchor.received:Infinity;
  const live=clockAnchor&&age>=0&&age<=15000;
  clockElement.dataset.live=String(Boolean(live));
  if(!live){clockElement.textContent='--:--:--';clockElement.removeAttribute('datetime');clockElement.title='Aguardando hora GPS validada.';return;}
  const date=new Date(clockAnchor.utc+age);
  clockElement.textContent=new Intl.DateTimeFormat('pt-BR',{timeZone:clockZone,hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'}).format(date);
  clockElement.setAttribute('datetime',date.toISOString());clockElement.title='Hora GPS · '+clockZone+' · '+new Intl.DateTimeFormat('pt-BR',{timeZone:clockZone,dateStyle:'short'}).format(date);
  clockElement.setAttribute('aria-label',clockElement.title+' '+clockElement.textContent);
  if(document.querySelector('#gps-clock-detail'))document.querySelector('#gps-clock-detail').textContent=clockElement.title+' · '+clockElement.textContent;
 }
 globalThis.gpsObserverForControl=()=>{
  const s=typeof skyObserver!=='undefined'?skyObserver.snapshot():null;
  if(!s?.positionValid||s.source!=='gpsd'||s.fix!==3||!Number.isFinite(s.heightEllipsoid)||s.heightEllipsoid< -500||s.heightEllipsoid>9000)throw Error('Aguarde fix GPS 3D recente com altitude elipsoidal válida.');
  return {latitude:s.latitude,longitude:s.longitude,height:s.heightEllipsoid,pressure:0};
 };
 function render(data){
  const fresh=data!==latest;
  latest=data;
  const valid=data?.source==='gpsd'&&data.simulated===false&&Object.hasOwn(labels,data.state);
  const state=valid?data.state:'unavailable';
  const instant=valid?data?.observer:null;
  if(instant?.timeSource==='gpsd'&&Number.isFinite(instant.utc)&&instant.fix===3){if(fresh)clockAnchor={utc:instant.utc,received:monotonic()};}
  else clockAnchor=null;
  renderClock();
  const number=v=>Number.isInteger(v)&&v>=0&&v<=512?String(v):'—';
  counter.textContent=valid?number(data.used)+'/'+number(data.visible):'—/—';
  button.dataset.state=state;
  const syncLabels={'synchronized':'KStars sincronizado','waiting-gps':'KStars aguardando GPS 3D e hora confiavel','waiting-idle':'KStars aguardando equipamentos ociosos','kstars-unavailable':'KStars indisponivel','sync-unconfirmed':'KStars: sincronizacao nao confirmada'};
  const syncStatus=syncLabels[data?.kstarsSync?.state];
  button.title='GPS · '+labels[state]+(valid&&[2,3].includes(data.fix)?' · '+data.fix+'D':'')+' · '+counter.textContent+' satélites em uso/visíveis';
  if(syncStatus)button.title+=' | '+syncStatus;
  button.setAttribute('aria-label',button.title);
  if(document.querySelector('#gps-detail-status'))document.querySelector('#gps-detail-status').textContent=button.title+(data?.observer?' · posição aplicada ao planetário · '+(Number.isFinite(data.observer.elevation)?'altitude GPS 3D':'altitude indisponível')+' · hora '+(data.observer.timeSource==='gpsd'?'GPS':'do Pi'):'');
 }
 function observer(data){
  if(typeof skyObserver==='undefined')return;
  const value=data?.source==='gpsd'&&data.simulated===false?data.observer:null;
  try{if(value?.source==='gpsd'&&[2,3].includes(value.fix)){skyObserver.update(value);return;}}catch{}
  if(skyObserver.snapshot().source==='gpsd')skyObserver.clear();
 }
 async function refresh(){
  if(busy||document.hidden)return;
  busy=true;const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),4000);
  try{
   const response=await fetch('/pwa/bridge/gps/observer',{cache:'no-store',signal:controller.signal});
   if(!response.ok)throw Error();const data=await response.json();render(data);observer(data);
  }catch{render(null);observer(null);}finally{clearTimeout(timeout);busy=false;}
 }
 button.addEventListener('click',()=>{
  utility('GPS · satélites e hora','<p id="gps-detail-status"></p><p id="gps-clock-detail"></p><label>Fuso do relógio<input id="gps-clock-zone" placeholder="America/Sao_Paulo" autocomplete="off"></label><button id="gps-clock-apply">Aplicar fuso</button><p class="hint">O instante vem do gpsd; o fuso padrão é o deste aparelho, não uma localização inferida. Você pode ajustar o identificador IANA acima. Funciona offline. A hora some após perda de dados recentes.</p><p class="hint">Contagem: satélites em uso / visíveis. Fix 3D não garante sozinho hora validada. Exigimos três épocas UTC estáveis e metadados de segundos intercalares ou concordância com o PPS publicado pelo gpsd para o mesmo receptor. KStars sincroniza quando os equipamentos estão ociosos. Este painel não aciona motores nem altera o relógio do Linux.</p>',()=>{
   document.querySelector('#gps-clock-zone').value=clockZone;
   document.querySelector('#gps-clock-apply').onclick=()=>{
    const value=document.querySelector('#gps-clock-zone').value.trim();
    try{if(value.length>64)throw Error();new Intl.DateTimeFormat('pt-BR',{timeZone:value});clockZone=value;try{localStorage.setItem('astroberry.gpsClockZone.v1',value);}catch{}renderClock();}
    catch{toast('Fuso inválido. Exemplo: America/Sao_Paulo.','GPS');}
   };
  });
  render(latest);
 });
 document.addEventListener('visibilitychange',()=>{clearInterval(timer);if(document.hidden){render(null);observer(null);return;}refresh();timer=setInterval(refresh,5000);});
 render(null);refresh();timer=setInterval(refresh,5000);setInterval(renderClock,1000);
})();

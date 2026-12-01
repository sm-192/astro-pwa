/* Real satellite counts only. Unknown is never rendered as zero. */
'use strict';
(()=>{
 const button=document.querySelector('#gps-button'),counter=document.querySelector('#gps-count');
 if(!button||!counter)return;
 const labels={'awaiting-authorization':'Aguardando autorização para ler o GPS','unavailable':'GPS indisponível','no-data':'GPS sem dados recentes','multiple-receivers':'Mais de um receptor GPS: seleção necessária','searching':'Buscando posição','fix':'Posição válida'};
 let latest=null,busy=false,timer;
 globalThis.gpsObserverForControl=()=>{
  const s=typeof skyObserver!=='undefined'?skyObserver.snapshot():null;
  if(!s?.positionValid||s.source!=='gpsd'||s.fix!==3||!Number.isFinite(s.heightEllipsoid)||s.heightEllipsoid< -500||s.heightEllipsoid>9000)throw Error('Aguarde fix GPS 3D recente com altitude elipsoidal válida.');
  return {latitude:s.latitude,longitude:s.longitude,height:s.heightEllipsoid,pressure:0};
 };
 function render(data){
  latest=data;
  const valid=data?.source==='gpsd'&&data.simulated===false&&Object.hasOwn(labels,data.state);
  const state=valid?data.state:'unavailable';
  const number=v=>Number.isInteger(v)&&v>=0&&v<=512?String(v):'—';
  counter.textContent=valid?number(data.used)+'/'+number(data.visible):'—/—';
  button.dataset.state=state;
  const syncLabels={'synchronized':'KStars sincronizado','waiting-gps':'KStars aguardando GPS 3D e hora confiavel','waiting-idle':'KStars aguardando sessao desconectada/operacao concluida','kstars-unavailable':'KStars indisponivel','sync-unconfirmed':'KStars: sincronizacao nao confirmada'};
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
  utility('GPS - satelites','<p id="gps-detail-status"></p><p class="hint">Contagem: satelites em uso / visiveis. GPS 3D sincroniza os formularios ociosos. KStars recebe localizacao e hora GPS automaticamente com Ekos desconectado e sem operacoes ativas ou polar preparado. Fix 2D permite apenas posicao no planetario; altitude de referencia 0 m. UTC GPS exige tres epocas 3D estaveis e segundos intercalares conhecidos. Sem UTC confiavel, o planetario usa a hora do Pi e KStars aguarda. Nenhum relogio do sistema operacional, captura ou movimento e acionado.</p>');
  render(latest);
 });
 document.addEventListener('visibilitychange',()=>{clearInterval(timer);if(document.hidden){render(null);observer(null);return;}refresh();timer=setInterval(refresh,5000);});
 render(null);refresh();timer=setInterval(refresh,5000);
})();

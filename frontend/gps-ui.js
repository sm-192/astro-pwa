/* Real satellite counts only. Unknown is never rendered as zero. */
'use strict';
(()=>{
 const button=document.querySelector('#gps-button'),counter=document.querySelector('#gps-count');
 if(!button||!counter)return;
 const labels={'awaiting-authorization':'Aguardando autorização para ler o GPS','unavailable':'GPS indisponível','no-data':'GPS sem dados recentes','multiple-receivers':'Mais de um receptor GPS: seleção necessária','searching':'Buscando posição','fix':'Posição válida'};
 let latest=null,busy=false,timer;
 function render(data){
  latest=data;
  const valid=data?.source==='gpsd'&&data.simulated===false&&Object.hasOwn(labels,data.state);
  const state=valid?data.state:'unavailable';
  const number=v=>Number.isInteger(v)&&v>=0&&v<=512?String(v):'—';
  counter.textContent=valid?number(data.used)+'/'+number(data.visible):'—/—';
  button.dataset.state=state;
  button.title='GPS · '+labels[state]+' · '+counter.textContent+' satélites em uso/visíveis';
  button.setAttribute('aria-label',button.title);
  if(document.querySelector('#gps-detail-status'))document.querySelector('#gps-detail-status').textContent=button.title;
 }
 async function refresh(){
  if(busy||document.hidden)return;
  busy=true;const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),4000);
  try{
   const response=await fetch('/pwa/bridge/gps',{cache:'no-store',signal:controller.signal});
   if(!response.ok)throw Error();render(await response.json());
  }catch{render(null);}finally{clearTimeout(timeout);busy=false;}
 }
 button.addEventListener('click',()=>{
  utility('GPS · satélites','<p id="gps-detail-status"></p><p class="hint">Contagem: satélites em uso / visíveis. Verde indica posição válida; laranja indica busca. — significa dado indisponível, não zero satélites. A leitura não configura a UART nem controla equipamentos.</p>');
  render(latest);
 });
 document.addEventListener('visibilitychange',()=>{clearInterval(timer);if(document.hidden){render(null);return;}refresh();timer=setInterval(refresh,5000);});
 render(null);refresh();timer=setInterval(refresh,5000);
})();

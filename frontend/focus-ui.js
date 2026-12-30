/* Focus uses explicit local commands; opening the panel only reads status. */
'use strict';
(function(){
 const camera=cameraControl;
 let data=null,pending=false,reading=null,note='',generation=0,mode='stars';
 const daylight=()=>mode==='daylight';
 const reasons={'no-stars':'Poucas estrelas isoladas. Confira a exposição e o foco grosso.','scene-changed':'As fotos não são comparáveis.','invalid-image':'Imagem inválida para medição.','unknown-range':'A imagem não informa uma faixa de intensidade confiável. Use RAW ou FITS inteiro.',
  'few-stars':'O autofoco requer pelo menos três estrelas. Use Medir foco para uma só.',
  'star-saturated':'Pico saturado. Reduza a exposição ou o ISO.',
  'no-texture':'Poucos detalhes na região. Aponte para um alvo com textura.',exposure:'Ajuste a exposição: imagem escura ou saturada.',
  'insufficient-samples':'Amostras insuficientes.','duplicate-position':'Posições repetidas na série.',
  'exposure-changed':'A iluminação variou entre as fotos. Repita com exposição e cena estáveis.',
  'peak-outside-range':'O melhor ponto ficou fora do intervalo. Ajuste a posição inicial ou o curso.',
  'flat-curve':'A curva não separou um melhor ponto de foco.','image-scale-changed':'A resolução mudou durante a série. Repita sem alterar a câmera.',
  'confirmation-failed':'A nova foto não confirmou a nitidez. Confira estabilidade e folga.'};
 const errors={
  'focus-hold-ended':'',
  'focus-center-confirmation':'A posição mudou. Confira a referência antes de confirmar.',
  'focus-center-unavailable':'Confira se a OnStep está parada e sem compensação de temperatura.',
  'focus-center-unconfirmed':'Centro não confirmado. Confira a posição interna antes de continuar.',
  'focus-custom-limits':'Revise os limites personalizados na configuração de foco.',
  'focus-resolution-unavailable':'Sem leitura dos micropassos do eixo 4.',
  'focus-command-rejected':'O driver não confirmou o destino. Confira a posição.',
  'focus-ack-conflict':'O contador chegou ao destino, mas o driver sinalizou erro. Confira o foco.',
  'busy':'O Pi está ocupado. Aguarde a próxima leitura.',
  'focus-ownership-lost':'A sessão de foco mudou. Confira a posição.',
  'focus-position-uncertain':'A posição mudou durante a operação.',
  'focus-scale-changed':'A escala mudou. Revise e salve a busca novamente.',
  'mount-channel-disconnected':'Conecte a OnStep e o Ekos para controlar o foco.',
  'mount-channel-stale':'Sem leitura recente da OnStep. Confira a conexão.',
  'camera-not-armed':'Prepare a câmera no painel Câmera antes de focar.',
  'invalid-settings':'Revise o formato e os parâmetros no painel Câmera.',
  'subsecond-preset-required':'Escolha um tempo de exposição suportado pela câmera.',
  'capture-ownership-lost':'A fila da câmera mudou. Confira a captura antes de repetir.',
  'focus-analysis-busy':'Aguarde a análise da imagem anterior.',
  'image-decode-failed':'Não foi possível ler a imagem. Use um arquivo completo das capturas.',
  'image-format-unsupported':'Use FITS, RAW, JPEG ou PNG para avaliar a nitidez.',
  'file-unavailable':'Arquivo indisponível. Confira o caminho nas capturas.',
  'invalid-path':'Informe um caminho relativo à pasta de capturas.',
  'focus-calibration-required':'Configure a busca antes de medir.',
  'focus-device-unavailable':'Conecte a OnStep para acessar o focador.',
  'focus-train-unavailable':'Selecione um perfil óptico do Ekos com o focador conectado.',
  'focus-camera-unavailable':'O perfil óptico de foco precisa da câmera conectada.',
  'focus-unavailable':'Foco indisponível. Confira a conexão do Ekos.',
  'ekos-not-ready':'Conecte o Ekos para acessar o foco.',
  'focus-limit-exceeded':'O movimento ultrapassaria o curso configurado.',
  'focus-travel-exceeds-limits':'A posição atual não tem margem para esse curso de autofoco.',
  'invalid-focus-settings':'Revise o curso, o passo e a tolerância.',
  'autofocus-failed':'O Ekos não encontrou um foco válido. Confira estrelas, exposição e curso.',
  'focus-insufficient-samples':'Amostras insuficientes para confirmar o foco.',
  'focus-timeout':'Tempo de foco esgotado. Foi solicitada parada.',
  'focus-stop-unconfirmed':'Parada não confirmada. Confira o equipamento.',
  'focus-response-uncertain':'Sem confirmação do Ekos. Confira o estado antes de repetir.',
  'focus-settings-unconfirmed':'O Ekos não confirmou os parâmetros de foco.',
  'focus-contract-unavailable':'Esta versão do Ekos não oferece o contrato de foco necessário.',
  'camera-operation-active':'Aguarde a captura terminar. Para medir ou usar o autofoco, pare o Live View.',
  'focus-preview-unavailable':'Confira se o vídeo está atualizando e se a câmera corresponde ao perfil de foco.',
  'equipment-operation-active':'Aguarde a operação em andamento.',
  'focus-operation-active':'Aguarde o foco atual ou use Parar.',
  'scheduler-not-idle':'O agendador do Ekos está em uso.',
  'cancelled':'Foco interrompido.',
  'system-shutting-down':'O sistema está desligando.'
 };
 const url=action=>{
  const u=new URL('bridge/focus'+(action?'/'+action:''),location.href);
  if(u.origin!==location.origin||!u.pathname.startsWith('/pwa/bridge/focus'))throw Error('Endereço de foco inválido.');
  return u;
 };
 const id=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('');
 const $f=selector=>document.querySelector('#focus-controls '+selector);
 function graph(){
  const svg=$f('#focus-curve');if(!svg)return;
  svg.replaceChildren();const samples=(data?.samples||[]).map(s=>({...s,value:daylight()?s.score:s.hfr})).filter(s=>Number.isFinite(s.position)&&Number.isFinite(s.value));
  if(!samples.length)return;
  const xs=samples.map(s=>s.position),ys=samples.map(s=>s.value),minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys);
  const points=samples.map(s=>[12+276*(s.position-minX)/Math.max(1,maxX-minX),78-66*(s.value-minY)/Math.max(.1,maxY-minY)]);
  const node=(tag,attrs)=>{const n=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v]of Object.entries(attrs))n.setAttribute(k,v);svg.append(n);};
  node('polyline',{points:points.map(p=>p.join(',')).join(' '),fill:'none',stroke:'#009933','stroke-width':1.5});
  for(const [cx,cy]of points)node('circle',{cx,cy,r:2.5,fill:'#bce8ca'});
 }
 function render(){
  if(!$f('#focus-status'))return;
  const hw=data?.hardware,configured=Boolean(data?.settings),busy=pending||data?.active||Boolean(press?.job);
  const readOnly=Boolean(hw&&data?.trainError&&!hw.directManual);
  const ready=Boolean(hw?.session&&hw.micronsPerStep>0&&!readOnly);
  $f('#focus-position').textContent=Number.isFinite(hw?.relative)?hw.relative.toLocaleString('pt-BR',{signDisplay:'exceptZero'}):'—';
  const last=data?.mode===mode?(data?.samples?.at(-1)||data?.result):null,value=daylight()?last?.score:last?.hfr;
  $f('#focus-hfr').parentElement.firstChild.textContent=daylight()?'Nitidez ':'HFR ';
  $f('#focus-hfr').textContent=Number.isFinite(value)?value.toLocaleString('pt-BR',{maximumFractionDigits:2})+(daylight()?'':' px'):'—';
  $f('#focus-mode').disabled=busy;
  $f('#focus-analyze').disabled=pending||data?.active||!$f('#focus-path').value;
  $f('#focus-samples').textContent=String(data?.samples?.length||0);
  const limits=data?.settings,step=$f('#focus-step'),increment=Number(step.value)||1;
  step.disabled=busy||Boolean(press);
  $f('#focus-hint').textContent=step.value==='hold'?'Segure para mover · solte para parar':'Micropassos por toque';
  $f('#focus-zero').disabled=!ready||busy||hw?.moving||hw?.conflict;
  const lower=Math.max(hw?.minimum??0,limits?.minimum??0),upper=Math.min(hw?.maximum??0,limits?.maximum??Infinity);
  const live=camera.data?.live,run=camera.data?.run;
  const video=Boolean(live?.active||live?.owned);
  const foreign=video&&(!live.owned||!live.active||camera.failure||!camera.data.ready||!hw?.cameras?.includes(camera.data.camera));
  const blocked=foreign||camera.data?.capabilities?.exposureBusy||hw?.conflict||Boolean(camera.data?.pendingCommand)||
   Boolean(run&&!['Idle','Complete','Aborted','Error'].includes(run.state));
  const down=hw?.position-lower,up=upper-hw?.position,remaining=Math.min(down,up);
  const near=ready&&remaining<300,custom=ready&&(lower!==hw.minimum||upper!==hw.maximum);
  const autoCenter=near&&!custom&&hw.autoCenter;
  const center=$f('#focus-center'),dialog=$f('#focus-center-dialog');
  center.hidden=!near||custom;
  center.disabled=busy||blocked||!hw?.canCenter||hw.moving;
  $f('#focus-margin').textContent=near&&!autoCenter?(down<=up?'−':'+')+' até '+Math.max(0,remaining):'';
  if(dialog.open&&(center.disabled||center.hidden||dialog.dataset.key!==hw.session+'/'+hw.position))dialog.close();
  for(const button of document.querySelectorAll('#focus-controls [data-focus-jog]')){
   const target=hw?.position+(button.dataset.focusJog==='in'?-1:1)*increment;
   button.disabled=press?.button!==button&&(!ready||busy||hw.moving||blocked||!Number.isFinite(target)||(!autoCenter&&(target<lower||target>upper)));
   if(press?.button===button&&(!ready||blocked||hw.session!==press.session))finish();
  }
  const train=data?.trains?.find(t=>t.id===data?.settings?.train);
  const cameraReady=ready&&configured&&data.settings.micronsPerStep===hw.micronsPerStep&&train?.camera===data?.settings?.camera&&hw.cameras?.includes(train.camera);
  $f('#focus-setup-note').textContent=video?'Durante o Live View, ajuste o foco com − e +.':!data?.trains?.length?'O autofoco precisa de um perfil do Ekos com focador.':!configured?'Defina o intervalo de busca antes do autofoco.':!cameraReady?'Confira a câmera do perfil de foco.':'';
  $f('#focus-measure').disabled=!cameraReady||busy||hw?.moving||video||blocked;
  $f('#focus-start').disabled=!cameraReady||busy||hw?.moving||video||blocked;
  $f('#focus-stop').disabled=!data?.csrf;
  $f('#focus-save').disabled=!ready||!data?.trains?.length||busy||video||blocked;
  $f('#focus-configuration').querySelectorAll('input,select').forEach(el=>el.disabled=busy);
  const states={preparing:'Ajustando foco…',recentering:'Verificando a referência…',moving:'Ajustando foco…',measuring:'Medindo foco…',autofocus:'Ajustando foco…',cancelled:'Foco interrompido.'};
  const quality=(data?.mode||'stars')===mode?data?.result?.quality:null;
  $f('#focus-status').textContent=data?.error==='focus-stop-unconfirmed'?errors[data.error]:note||(data?.error?errors[data.error]||'Não foi possível concluir o foco.':
   data?.active?states[data.state]||'Focando…':quality==='converged'?'Autofoco concluído.':quality==='measured'?'Medição concluída.':
   !data?'Consultando foco…':readOnly?'Foco conectado · só leitura. Confira o perfil no Ekos.':foreign?'Aguardando vídeo da câmera neste perfil.':blocked?'Aguarde o fim da operação.':
   !autoCenter&&hw?.position===lower?'No limite inferior. Use +.':!autoCenter&&hw?.position===upper?'No limite superior. Use −.':hw?.directManual?'Foco manual · OnStep':'');
  if((ready||data?.result?.savedImage)&&!note&&!data?.error&&!data?.active&&data?.mode===mode){
   if(quality==='inconclusive')$f('#focus-status').textContent=reasons[data.result.reason]||'Medição inconclusiva.';
   else if(quality==='measured'&&daylight())$f('#focus-status').textContent='Nitidez medida. Valores maiores indicam mais detalhe na mesma cena e região.';
   else if(quality==='measured'&&last?.stars){
    const width=Number.isFinite(last.fwhm)?' · FWHM '+last.fwhm.toLocaleString('pt-BR',{maximumFractionDigits:2})+' px':'';
    $f('#focus-status').textContent=last.stars+(last.stars===1?' estrela':' estrelas')+width+
     (last.stars<3?' · Ajuste manual. Autofoco requer 3 estrelas.':' · Menor HFR indica melhor foco.');
   }
   else if(quality==='converged')$f('#focus-status').textContent='Melhor posição da série '+(data.result.position-hw.position+hw.relative)+' · confirmada com nova foto.';
  }
  if(!note&&!busy&&!data?.error&&ready){
   if(data.result?.quality==='recentered')$f('#focus-status').textContent='Referência centralizada. Posição relativa zerada.';
   else if(near&&!autoCenter&&remaining===0)$f('#focus-status').textContent=custom?'Limite personalizado. Confira os ajustes de foco.':'Limite da OnStep. Confira o rastreio e a compensação de temperatura.';
  }
  graph();
 }
 async function refresh(){
  if(reading)return reading;
  reading=(async()=>{
   const previous=data?.hardware?.session,previousTrainError=data?.trainError;
   try{
    const response=await fetch(url(),{cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(5000)});
    if(!response.ok)throw Error(response.status===429?'busy':'read');
    data=await response.json();
    if(note===errors.busy||note==='Sem leitura do foco. Aguardando o Pi.')note='';
   }catch(error){
    // Keep STOP available for the current session, never reuse stale position.
    data=data?.csrf?{csrf:data.csrf,active:data.active,state:data.state,error:data.error}:null;
    note=error.message==='busy'?errors.busy:'Sem leitura do foco. Aguardando o Pi.';
   }
   if(data?.hardware?.session&&(previous!==data.hardware.session||previousTrainError!==data.trainError))fill();
   render();
  })();
  try{await reading;}finally{reading=null;}
 }
 async function command(action,extra={}){
  if(pending&&action!=='stop')return;
  if(!data?.csrf){note='Aguarde a leitura do foco.';render();return;}
  pending=true;note=action==='stop'?'Solicitando parada…':['nudge','jog'].includes(action)?'Ajustando foco…':'Enviando…';render();
  try{
   const response=await fetch(url(action),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Astroberry-CSRF':data.csrf},body:JSON.stringify({...extra,...(['stop','day-analyze','star-analyze'].includes(action)?{}:{session:data.hardware?.session}),requestId:id()}),signal:AbortSignal.timeout(12000)});
   const value=await response.json();if(!response.ok)throw Error(errors[value.error]||'Comando de foco não confirmado.');
   note=action==='configure'?'Configuração salva.':'';
   if(reading)await reading;await refresh();
  }catch(error){note=error.message;}
  finally{pending=false;render();}
 }
 function fill(){
  if(!$f('#focus-train'))return;
  const settings=data?.settings||{},trains=data?.trains||[],select=$f('#focus-train');
  select.replaceChildren();
  if(!trains.length){const option=document.createElement('option');option.textContent='Nenhum perfil com focador';option.value='';select.append(option);}
  for(const train of trains){const option=document.createElement('option');option.value=train.id;option.textContent=train.name;select.append(option);}
  if(trains.some(t=>t.id===settings.train))select.value=settings.train;
  const cameras=$f('#focus-camera');cameras.replaceChildren();
  const names=new Set([...(data?.hardware?.cameras||[]),settings.camera,...trains.map(t=>t.camera)].filter(n=>n&&n!=='--'));
  const empty=document.createElement('option');empty.value='--';empty.textContent='Selecionar câmera';cameras.append(empty);
  for(const name of names){const option=document.createElement('option');option.value=name;option.textContent=name;cameras.append(option);}
  cameras.value=settings.camera||trains.find(t=>t.id===select.value)?.camera||'--';
  select.onchange=()=>{cameras.value=trains.find(t=>t.id===select.value)?.camera||'--';};
  const defaults={minimum:data?.hardware?.minimum,maximum:data?.hardware?.maximum,step:10,travel:40,fine:2,tolerance:10};
  for(const key of Object.keys(defaults))$f('[name='+key+']').value=settings[key]??defaults[key]??'';
 }
 // Only one gesture can own the focuser. A release is scoped to its job,
 // including when it crosses a delayed hold response on the network.
 let press=null;
 function visible(p){
  return p.button.isConnected&&!document.hidden&&!$('#utility-panel').hidden&&p.button.getClientRects().length>0;
 }
 async function gesturePost(p,action,body){
  const response=await fetch(url(action),{method:'POST',credentials:'same-origin',keepalive:action==='release',
   headers:{'Content-Type':'application/json','X-Astroberry-CSRF':p.csrf},
   body:JSON.stringify({requestId:id(),...body}),signal:AbortSignal.timeout(action==='renew'?450:4500)});
  const result=await response.json();
  if(!response.ok||!result.accepted)throw Error(errors[result.error]??'Ajuste interrompido. Confira o foco.');
  return result;
 }
 function tap(button){
  const steps=Number($f('#focus-step').value);
  if(!pending&&!press&&!button.disabled&&steps)command(data?.settings?'jog':'nudge',{direction:button.dataset.focusJog,steps});
 }
 function finish(tapped=false){
  const p=press;
  if(!p)return;
  press=null;
  $f('#focus-step').disabled=false;
  p.button.removeAttribute('aria-pressed');
  if(p.button.hasPointerCapture(p.pointer))p.button.releasePointerCapture(p.pointer);
  if(!p.job){
   if(tapped&&visible(p)&&data?.hardware?.session===p.session)tap(p.button);
   return;
  }
  pending=true;
  render();
  gesturePost(p,'release',{job:p.job}).catch(()=>{note='Confira a parada do foco.';})
   .finally(async()=>{if(reading)await reading;await refresh();pending=false;render();});
 }
 async function hold(p){
  if(press!==p)return;
  if(!visible(p)||p.button.disabled||data?.hardware?.session!==p.session)return finish();
  p.job=id();
  render();
  try{
   const reply=await gesturePost(p,'hold',{requestId:p.job,session:p.session,direction:p.button.dataset.focusJog});
   if(reply.job!==p.job)throw Error('Gesto de foco não confirmado.');
   if(press!==p){
    await gesturePost(p,'release',{job:p.job});
    return;
   }
   let sequence=0;
   while(press===p){
    if(!visible(p)||data?.hardware?.session!==p.session)return finish();
    await gesturePost(p,'renew',{job:p.job,sequence:++sequence});
    await new Promise(resolve=>setTimeout(resolve,120));
   }
  }catch(error){
   if(press===p){note=error.message;finish();}
  }
 }
 function bindJog(button){
  button.oncontextmenu=e=>e.preventDefault();
  button.onpointerdown=e=>{
   if(!e.isPrimary||e.button!==0||press||pending||button.disabled||!data?.csrf)return;
   e.preventDefault();
   button.setPointerCapture(e.pointerId);
   const p=press={button,pointer:e.pointerId,session:data.hardware.session,csrf:data.csrf};
   note='';button.setAttribute('aria-pressed','true');
   const step=$f('#focus-step');
   step.disabled=true;
   if(step.value==='hold')hold(p);
  };
  button.onpointermove=e=>{
   if(press?.pointer!==e.pointerId)return;
   const r=button.getBoundingClientRect();
   if(!(e.buttons&1)||e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)finish();
  };
  button.onpointerup=e=>{if(press?.pointer===e.pointerId)finish(true);};
  button.onpointercancel=button.onlostpointercapture=e=>{if(press?.pointer===e.pointerId)finish();};
  button.onclick=e=>{if(e.detail===0&&!(e instanceof PointerEvent&&e.pointerType))tap(button);};
 }
 window.addEventListener('pointerdown',e=>{if(press&&press.pointer!==e.pointerId)finish();},true);
 for(const event of ['blur','pagehide'])window.addEventListener(event,()=>finish());
 document.addEventListener('visibilitychange',()=>{if(document.hidden)finish();});
 new MutationObserver(()=>{if(press&&!visible(press))finish();})
  .observe($('#utility-panel'),{attributes:true,childList:true,subtree:true});
 async function open(){
  finish();
  const token=++generation;note='';
  utility('Foco',`
   <section id="focus-controls">
    <div class="focus-readouts"><span>Posição relativa <strong id="focus-position">—</strong></span><span id="focus-margin"></span></div>
    <div class="focus-manual">
     <button type="button" data-focus-jog="in" aria-label="Diminuir posição de foco">−</button>
     <select id="focus-step" aria-label="Ajuste do foco" aria-describedby="focus-hint">
      <option value="1">1</option><option value="10">10</option><option value="100">100</option><option value="300">300</option><option value="hold">Segurar</option>
     </select>
     <button type="button" data-focus-jog="out" aria-label="Aumentar posição de foco">+</button>
    </div>
    <div id="focus-hint" class="focus-hint">Micropassos por toque</div>
    <div class="focus-actions"><button id="focus-zero" type="button">Zerar posição</button><button id="focus-stop" type="button">Parar</button></div>
    <dialog id="focus-center-dialog" aria-labelledby="focus-center-title">
     <strong id="focus-center-title">Recentralizar a referência?</strong>
     <p id="focus-center-description"></p>
     <p>O contador relativo voltará a zero. A lente continua no mesmo lugar e pode estar perto do fim de curso.</p>
     <div class="focus-actions"><button type="button" id="focus-center-cancel" autofocus>Cancelar</button><button type="button" id="focus-center-confirm" class="green">Confirmar</button></div>
    </dialog>
    <p id="focus-status" role="status" aria-live="polite">Consultando foco…</p>
    <details id="focus-advanced"><summary>Ajustes e autofoco</summary>
     <button type="button" id="focus-center" hidden>Recentralizar na OnStep</button>
     <p id="focus-setup-note"></p>
     <div class="focus-readouts"><span>HFR <strong id="focus-hfr">—</strong></span><span>Amostras <strong id="focus-samples">0</strong></span></div>
     <svg id="focus-curve" viewBox="0 0 300 90" role="img" aria-label="Qualidade do foco por posição"></svg>
     <div class="focus-actions"><button id="focus-measure" type="button">Medir foco</button><button id="focus-start" type="button" class="green">Autofoco fino</button></div>
     <details id="focus-configuration"><summary>Configurar busca automática</summary>
      <form id="focus-settings">
       <label>Conjunto óptico do Ekos<select id="focus-train"></select></label>
       <label>Câmera do conjunto<select id="focus-camera"></select></label>
       <p>Limites lógicos em micropassos. Reduza se necessário. Zerar o contador mantém esses limites.</p>
       <div class="focus-settings-grid">
        <label>Mínimo interno<input name="minimum" type="number" min="0" max="10000000" step="1" required></label>
        <label>Máximo interno<input name="maximum" type="number" min="1" max="10000000" step="1" required></label>
        <label>Incremento inicial<input name="step" type="number" min="2" max="25" step="1" required></label>
        <label>Raio por lado<input name="travel" type="number" min="4" max="100" step="1" required></label>
       </div>
       <label>Incremento fino<input name="fine" type="number" min="1" max="12" step="1" required></label><label>Tolerância final (%)<input name="tolerance" type="number" min="0.1" max="20" step="0.1" required></label>
       <p>Use um raio de 2, 3 ou 4 incrementos iniciais. O incremento fino pode ter até metade do inicial.</p>
       <button id="focus-save" type="submit">Salvar configuração</button>
      </form>
     </details>
    </details>
   </section>`);
  $('#utility-panel').classList.add('focus-panel');
  const modes=document.createElement('div');
  modes.innerHTML='<label class="focus-mode-label">Avaliação<select id="focus-mode"><option value="stars">Estrelas · HFR</option><option value="daylight">Diurno · nitidez</option></select></label><div id="focus-day-controls"><div class="focus-settings-grid"><label>Exposição · s<input id="focus-day-exposure" type="number" min="0.00001" max="10" step="any" value="0.01"></label><label>Região central<select id="focus-roi"><option value="0.25">25%</option><option value="0.5" selected>50%</option><option value="0.8">80%</option></select></label></div><details><summary>Analisar foto salva</summary><label>Caminho nas capturas<input id="focus-path" placeholder="alvo_data/light/foto.fits" maxlength="1024"></label><button id="focus-analyze" type="button">Analisar foto</button></details></div>';
  $f('#focus-advanced').querySelector('summary').after(modes);$f('#focus-mode').value=mode;
  $f('#focus-step').onchange=()=>{note='';render();};
  $f('#focus-zero').onclick=()=>command('zero');
  const dialog=$f('#focus-center-dialog');
  $f('#focus-center').onclick=()=>{
   const hw=data.hardware;
   dialog.dataset.key=hw.session+'/'+hw.position;
   $f('#focus-center-description').textContent='A coordenada interna da OnStep passará de '+hw.position+' para '+Math.round((hw.minimum+hw.maximum)/2).toLocaleString('pt-BR')+' micropassos, sem mover o motor.';
   dialog.showModal();
  };
  $f('#focus-center-cancel').onclick=()=>dialog.close();
  $f('#focus-center-confirm').onclick=()=>{
   if(!dialog.open)return;
   dialog.close();
   const hw=data?.hardware;
   if(!hw||dialog.dataset.key!==hw.session+'/'+hw.position)return;
   command('recenter',{position:hw.position,confirmCenter:true});
  };
  $f('#focus-day-exposure').value=daylight()?0.01:1;
  $f('#focus-mode').onchange=event=>{mode=event.target.value;$f('#focus-day-exposure').value=daylight()?0.01:1;note='';render();};
  $f('#focus-path').value=globalThis.imagePreviewUI?.current||(typeof camera!=='undefined'?camera.data?.run?.latestImage:'')||'';
  $f('#focus-path').oninput=render;
  $f('#focus-analyze').onclick=()=>command(daylight()?'day-analyze':'star-analyze',{path:$f('#focus-path').value,roi:Number($f('#focus-roi').value)});
  for(const button of document.querySelectorAll('[data-focus-jog]'))bindJog(button);
  const evaluate=action=>{

   if(!$f('#focus-day-exposure').reportValidity())return;
   if(typeof camera==='undefined'||!camera.data?.ready||!camera.data.armed){note='Prepare a câmera no painel Câmera.';render();return;}
   return command(daylight()?'day-'+action:action,{roi:Number($f('#focus-roi').value),settings:{...camera.settings,camera:camera.data.camera,exposure:Number($f('#focus-day-exposure').value),quantity:1,frameType:'LIGHT',encoding:'FITS',target:daylight()?'foco-diurno':'foco-estelar'}});
  };
  $f('#focus-measure').onclick=()=>evaluate('measure');$f('#focus-start').onclick=()=>evaluate('start');$f('#focus-stop').onclick=()=>{finish();command('stop');};
  $f('#focus-settings').onsubmit=event=>{
   event.preventDefault();const train=data?.trains?.find(t=>t.id===$f('#focus-train').value);if(!train){note='Selecione um perfil óptico com focador.';render();return;}
   const settings={micronsPerStep:data.hardware.micronsPerStep,train:train.id,focuser:train.focuser,camera:$f('#focus-camera').value||'--'};
   for(const key of ['minimum','maximum','step','travel','fine','tolerance'])settings[key]=Number($f('[name='+key+']').value);
   if(settings.travel%settings.step||settings.travel<2*settings.step||settings.travel>4*settings.step||2*settings.fine>settings.step){
    note='Confira o raio e o incremento fino.';render();return;
   }
   command('configure',{settings});
  };
  render();await refresh();if(token===generation){fill();render();}
 }
 setInterval(()=>{if(!document.hidden&&!pending&&($f('#focus-status')&&!$('#utility-panel').hidden||data?.active))refresh();},1000);
 globalThis.focusUI={open,refresh};
})();

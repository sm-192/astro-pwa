/* Sequência simulada em memória, independente do painel aberto. */
'use strict';
const sequence=bridge.sequence;
const sequenceLabels={idle:'Pronta',running:'Em andamento',paused:'Pausada',completed:'Concluída',cancelled:'Cancelada'};
let sequenceTimer=null,lastSequenceStatus='idle';
const seconds=value=>value.toLocaleString('pt-BR',{maximumFractionDigits:1})+' s';
function startSequence(){
  if(globalThis.cameraControl?.real)return globalThis.cameraControl.shutter();
  if(typeof planningState!=='undefined'&&planningState.mode){toast('Confirme ou cancele o posicionamento primeiro.');return;}
  if(sequence.active)return;
  if(typeof targetSession!=='undefined'&&targetSession.pending){toast('Aguarde o GoTo simulado terminar.');return;}
  if(rotation.pending){toast('Aguarde a rotação simulada terminar.');return;}
  try{
    if(typeof leavePlanetarium==='function')leavePlanetarium();
    sequence.start({exposure:state.exposure,quantity:state.mode==='Única'?1:state.quantity,iso:state.iso,format:state.format,frameType:state.frameType,target:state.target,profile:activeProfile.name,camera:activeProfile.camera.model});
    $('#utility-panel').hidden=true;hideMount();closeFraming();
    state.framing=true;$('#stage').classList.add('framing-active');$('#fov-frame').hidden=false;positionImage();
    renderSequence();toast('Sequência fictícia iniciada. Nenhuma imagem real será criada.');
  }catch(error){toast(error.message);}
}
function pauseOrResume(){
  if(globalThis.cameraControl?.real)return globalThis.cameraControl.shutter();
  if(sequence.status==='running')sequence.pause();else if(sequence.status==='paused')sequence.resume();
  renderSequence();
}
function cancelSequence(){
  if(globalThis.cameraControl?.real)return globalThis.cameraControl.command('abort');
  const result=sequence.cancel();renderSequence();
  if(result.status==='cancelled')toast('Sequência fictícia cancelada. Metadados das imagens simuladas concluídas preservados.');
}
function renderSequence(){
  if(globalThis.cameraControl?.real){globalThis.cameraControl.render();return;}
  globalThis.cameraControl?.syncFrame();
  const snap=sequence.tick();
  if(snap.status==='completed'&&lastSequenceStatus!=='completed')toast('Sequência fictícia concluída. Nenhum arquivo de imagem foi gerado.');
  lastSequenceStatus=snap.status;
  if(snap.status==='running'&&sequenceTimer===null)sequenceTimer=setInterval(renderSequence,150);
  if(snap.status!=='running'&&sequenceTimer!==null){clearInterval(sequenceTimer);sequenceTimer=null;}
  $('#sequence-badge').hidden=snap.status==='idle';
  $('#stage').classList.toggle('session-count-visible',snap.status!=='idle');
  const countText='SIM · '+snap.completed+'/'+snap.quantity;
  if($('#sequence-badge').textContent!==countText)$('#sequence-badge').textContent=countText;
  $('#sequence-badge').setAttribute('aria-label',snap.completed+' de '+snap.quantity+' imagens simuladas; faltam '+snap.remainingCount);
  $('#sequence-badge').title=sequenceLabels[snap.status]+' · '+snap.completed+' de '+snap.quantity+' imagens simuladas';
  $('#shutter').style.setProperty('--exposure-percent',snap.framePercent.toFixed(2));
  $('#shutter').setAttribute('aria-description','Exposição simulada '+Math.floor(snap.framePercent)+'%; '+snap.completed+' de '+snap.quantity+' imagens');
  $('#exposure-clock').hidden=!snap.active;
  $('#exposure-clock').textContent=seconds(snap.frameElapsed)+' / '+seconds(snap.exposure);
  $('#shutter').classList.toggle('sequence-running',snap.status==='running');
  $('#shutter').classList.toggle('sequence-paused',snap.status==='paused');
  const action=snap.status==='running'?'Pausar sequência simulada':snap.status==='paused'?'Retomar sequência simulada':'Iniciar captura simulada';
  $('#shutter').setAttribute('aria-label',action);$('#shutter').title=action;
  for(const id of ['#iso-button','#exposure-button','#capture-mode'])$(id).disabled=snap.active;
  if(snap.status!=='idle')$('#capture-count').textContent='SIM · '+snap.completed+'/'+snap.quantity+' · '+sequenceLabels[snap.status];
  positionSessionCounter();
  if(!$('#capture-form'))return;
  for(const [id,value] of [['#capture-exposure',state.exposure],['#capture-quantity',state.quantity],['#capture-iso',state.iso],['#capture-kind',state.mode],['#capture-format',state.format],['#capture-frame-type',state.frameType]]){
    const input=$(id);input.disabled=snap.active||(id==='#capture-quantity'&&state.mode==='Única');
    if(document.activeElement!==input)input.value=id==='#capture-quantity'&&state.mode==='Única'?1:value;
  }
  $('#capture-start').disabled=snap.active;
  $('#capture-start').hidden=snap.active;
  $('#capture-actions').hidden=!snap.active;
  $('#capture-pause').disabled=!snap.active;
  $('#capture-pause').textContent=snap.status==='paused'?'Retomar':'Pausar';
  $('#capture-cancel').disabled=!snap.active;
  $('#capture-progress').hidden=snap.status==='idle';
  $('#capture-state').hidden=snap.status==='idle';$('#capture-total').hidden=snap.status==='idle';
  $('#capture-progress').value=snap.percent;
  $('#capture-state').textContent=sequenceLabels[snap.status]+' · SIMULAÇÃO';
  $('#capture-total').textContent=snap.quantity?snap.completed+' de '+snap.quantity+' imagens simuladas concluídas':'Configure exposição e quantidade para iniciar.';
  $('#capture-frame').textContent=snap.active?'Imagem '+(snap.completed+1)+' · '+seconds(snap.frameElapsed)+' / '+seconds(snap.exposure)+' · faltam '+seconds(snap.remaining):'Nenhuma câmera conectada. A imagem de demonstração permanece igual.';
  const history=$('#capture-history');
  if(history.dataset.revision!==String(snap.historyRevision)){
    history.replaceChildren();const records=sequence.history().slice(-30).reverse();
    for(const record of records){
      const item=document.createElement('li');
      item.textContent='Lote '+record.run+' · #'+record.index+' · '+seconds(record.exposure)+' · ISO '+record.iso+' · '+record.frameType+' / '+record.format+(record.target?' · '+record.target.designation:'');
      history.append(item);
    }
    if(!records.length){const item=document.createElement('li');item.textContent='Nenhuma imagem simulada concluída.';history.append(item);}
    history.dataset.revision=String(snap.historyRevision);
  }
}
function openCapturePanel(){
  if(globalThis.cameraControl?.real)return globalThis.cameraControl.open();
  utility('Configuração da câmera','<p class="profile-notice">SIMULAÇÃO · sem conexão com KStars ou câmera.</p><button type="button" id="camera-integration-button">Usar câmera real · Ekos</button><p id="capture-camera-info"></p><p id="capture-session-target" class="hint"></p>'+
    '<form id="capture-form"><div class="capture-grid"><label>Modo<select id="capture-kind"><option>Única</option><option>Sequência</option></select></label><label>Quantidade<input id="capture-quantity" type="number" min="1" max="999" step="1" required></label>'+ 
    '<label>Exposição · s<input id="capture-exposure" type="number" min="0.001" max="3600" step="any" required></label><label>ISO<select id="capture-iso"><option>100</option><option>200</option><option>400</option><option>800</option><option>1600</option><option>3200</option></select></label>'+ 
    '<label>Formato<select id="capture-format"><option>FITS</option><option>RAW</option><option>JPEG</option></select></label><label>Tipo de quadro<select id="capture-frame-type"><option value="LIGHT">Light</option><option value="DARK">Dark</option><option value="FLAT">Flat</option><option value="BIAS">Bias</option></select></label></div>'+ 
    '<button id="capture-start" class="green" type="submit">Aplicar e iniciar simulação</button></form>'+ 
    '<div class="capture-actions" id="capture-actions"><button id="capture-pause" type="button">Pausar</button><button id="capture-cancel" type="button">Cancelar</button></div>'+ 
    '<h3 id="capture-state"></h3><progress id="capture-progress" max="100" value="0" aria-label="Progresso da sequência simulada"></progress>'+ 
    '<p id="capture-total"></p><p id="capture-frame" class="hint"></p>'+ 
    '<details class="capture-history-details"><summary>Histórico simulado · últimas 30</summary><ol id="capture-history"></ol></details>'+ 
    '<p class="hint">Sensor, óptica e perfis em Equipamentos. Recarregar encerra a simulação.</p>',()=>{
      $('#utility-panel').classList.add('capture-panel');
      $('#camera-integration-button').addEventListener('click',()=>globalThis.cameraControl?.enter());
      $('#capture-camera-info').textContent=activeProfile.camera.model+' · perfil '+activeProfile.name;
      $('#capture-session-target').textContent=state.target?'Alvo da sessão: '+state.target.designation+' · '+state.target.name:'Alvo da sessão: não definido.';
      const configure=()=>{
        if(sequence.active)return;
        const exp=$('#capture-exposure'),qty=$('#capture-quantity');
        if(exp.value!==''&&exp.validity.valid)state.exposure=exp.valueAsNumber;
        if(!qty.disabled&&qty.value!==''&&qty.validity.valid)state.quantity=qty.valueAsNumber;
        state.mode=$('#capture-kind').value;state.iso=Number($('#capture-iso').value);
        state.format=$('#capture-format').value;state.frameType=$('#capture-frame-type').value;
        $('#capture-mode').textContent=state.mode==='Única'?'Preview':'Sequência';$('#iso-value').textContent=state.iso;$('#exposure-value').textContent=seconds(state.exposure);
        renderSequence();
      };
      for(const id of ['#capture-exposure','#capture-quantity','#capture-iso','#capture-kind','#capture-format','#capture-frame-type'])$(id).addEventListener('input',configure);
      $('#capture-form').addEventListener('submit',event=>{event.preventDefault();if(!$('#capture-form').reportValidity())return;configure();startSequence();});
      $('#capture-pause').addEventListener('click',pauseOrResume);
      $('#capture-cancel').addEventListener('click',cancelSequence);
      renderSequence();
      globalThis.cameraControl?.syncFrame();
    });
}
$('#shutter').addEventListener('click',()=>sequence.active?pauseOrResume():startSequence());
$('#capture-mode').addEventListener('click',()=>{
  if(globalThis.cameraControl?.real){globalThis.cameraControl.open();return;}
  if(sequence.active)return;
  state.mode=state.mode==='Sequência'?'Única':'Sequência';$('#capture-mode').textContent=state.mode==='Única'?'Preview':'Sequência';
});
$('#camera-config-button').addEventListener('click',()=>{
  if(!$('#utility-panel').hidden&&$('#capture-form'))$('#utility-panel').hidden=true;
  else openCapturePanel();
});
function positionSessionCounter(){
  const badge=$('#sequence-badge'),plane=$('#image-plane'),frame=$('#fov-frame');
  if(badge.hidden||!plane.clientWidth||!plane.clientHeight)return;
  const corner=F.fieldCorner(parseFloat(frame.style.width)||0,parseFloat(frame.style.height)||0,typeof displayFieldAngle==='function'?displayFieldAngle():rotation.desiredAngle);
  const x=Math.max(badge.offsetWidth+4,Math.min(plane.clientWidth-4,frame.offsetLeft+corner.x));
  const y=Math.max(badge.offsetHeight+4,Math.min(plane.clientHeight-4,frame.offsetTop+corner.y-4));
  badge.style.left=x+'px';badge.style.top=y+'px';
}
document.addEventListener('visibilitychange',()=>{if(sequence.status==='running')renderSequence();});
renderSequence();

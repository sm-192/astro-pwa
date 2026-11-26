/* Offline astrometry of saved FITS. No mount/camera commands. */
'use strict';
(function(){
 let data=null,selected='',loading=false,pending=false,timer=null;
 const errors={'alignment-needs-fits':'Selecione um arquivo FITS 2D.',
  'solver-busy':'O solver está ocupado com outra medição. Aguarde e tente novamente.',
  'alignment-busy':'Já existe uma resolução em andamento.',
  'image-not-solved':'Não foi possível resolver. Confira foco, estrelas, campo informado e cobertura dos índices.',
  'solver-timeout':'Tempo limite do solver atingido.',
  'fits-utc-required':'O FITS precisa informar DATE-OBS em UTC.',
  'capture-writing':'A imagem ainda não foi confirmada como concluída.',
  'solver-unavailable':'Solver offline indisponível no Pi.',
  'indexes-unavailable':'Índices offline indisponíveis.',
  'cancelled':'Operação cancelada.',
  'camera-not-armed':'Habilite a câmera real antes de capturar.',
  'ekos-not-ready':'Conecte a câmera no Ekos antes de capturar.',
  'camera-only-required':'Nesta etapa use um perfil somente câmera.',
  'capture-stop-unconfirmed':'Parada não confirmada. Confira a captura no Ekos antes de repetir.',
  'capture-state-unavailable':'Estado da captura não confirmado. Confira o Ekos antes de repetir.',
  'capture-file-unavailable':'Exposição terminou, mas o FITS não foi localizado.',
  'capture-not-completed':'A captura foi interrompida ou falhou.',
  'capture-timeout':'A captura excedeu o tempo de espera.',
  'live-view-active':'Pare o Live View antes de capturar.',
  'capture-ownership-lost':'A fila mudou. Confira o Ekos antes de continuar.'};
 Object.assign(errors,{'mount-not-armed':'Habilite a montagem real primeiro.',
  'equipment-operation-active':'Existe outra operação de equipamentos em andamento.',
  'target-outside-limits':'Destino fora dos limites de altitude/ângulo horário.',
  'observer-clock-mismatch':'Localização/horário divergem do KStars.',
  'enable-native-altitude-limits':'Ative os limites de altitude no painel da montagem.',
  'mount-parked':'Montagem estacionada.',
  'centering-not-converged':'Limite de tentativas atingido. Confira o último erro medido.',
  'centering-error-too-large':'Erro maior que 5°. Correção interrompida para revisão.',
  'centering-near-pole':'Centralização corretiva indisponível a menos de 10° dos polos.'});
 async function request(action,body){
  const url=new URL('bridge/alignment'+(action?'/'+action:''),location.href);
  if(url.origin!==location.origin||!url.pathname.startsWith('/pwa/bridge/alignment'))throw Error('Endereço inválido.');
  const options={method:body?'POST':'GET',cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(12000),headers:{Accept:'application/json'}};
  if(body){options.headers['Content-Type']='application/json';options.headers['X-Astroberry-CSRF']=data?.csrf||'';
   options.body=JSON.stringify({...body,requestId:Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('')});}
  const response=await fetch(url,options),value=await response.json();
  if(!response.ok)throw Error(errors[value.error]||'Não foi possível processar a resolução.');return value;
 }
 async function refresh(){
  if(loading)return;loading=true;
  try{
   const value=await request('');
   if(value.schemaVersion!==1||value.source!=='plate-alignment'||value.simulated!==false||typeof value.mountCommandsEnabled!=='boolean')throw Error('Resposta astrométrica inválida.');
   data=value;render();
  }catch(error){if($('#alignment-status'))$('#alignment-status').textContent=error.message;}
  finally{loading=false;}
 }
 async function command(action,body={}){
  if(pending)return;pending=true;render();
  if(action!=='cancel')globalThis.polarCorrectionUI?.pause();
  try{await request(action,body);}
  catch(error){toast(error.message,'PLATE SOLVE');}
  finally{while(loading)await new Promise(resolve=>setTimeout(resolve,50));await refresh();pending=false;render();}
 }
 function selectedTarget(){
  const t=state.target;
  if(!t||!Number.isFinite(t.ra)||!Number.isFinite(t.dec)||!['J2000','ICRS'].includes(t.frame||'J2000'))return null;
  return {name:(t.designation||t.name||'Alvo selecionado').slice(0,120),raDegrees:t.ra*15,decDegrees:t.dec,frame:t.frame||'J2000'};
 }
 function render(){
  if(!$('#alignment-panel'))return;
  const busy=pending||data?.state==='solving',r=data?.result,s=r?.solution,c=r?.comparison;
  $('#alignment-status').textContent=!data?'Consultando solver no Pi…':data.error?errors[data.error]||'Falha ao resolver a imagem.':data.state==='solving'?(data.phase==='slewing'?'Movimentando montagem REAL…':data.phase==='capturing'?'Capturando um Light FITS real no Pi…':'Preparando/resolvendo pixels no Pi…'):(data.iterations?.length?'Centralização concluída com '+data.iterations.length+' medida(s).':r?'Imagem resolvida · nenhuma movimentação enviada.':'Selecione um FITS salvo ou capture uma medida real.');
  $('#alignment-path').value=selected;
  $('#alignment-target').textContent=selectedTarget()?'Comparar com: '+selectedTarget().name+' · '+selectedTarget().frame:'Sem alvo selecionado: será mostrado somente o campo resolvido.';
  $('#alignment-solve').disabled=busy||!data||!data.solverAvailable||!data.indexesReady||!selected;
  $('#alignment-cancel').disabled=pending||data?.state!=='solving';
  $('#alignment-path').disabled=busy;$('#alignment-fov').disabled=busy;$('#alignment-tolerance').disabled=busy;
  $('#alignment-last').disabled=busy||!cameraControl.data?.run?.latestImage?.match(/\.(fits?|fts)$/i);
  const cam=cameraControl,caps=cam.data?.capabilities;
  const ready=cam.real&&cam.data?.ready&&cam.data.armed&&!cam.active()&&!cam.data?.live?.active&&caps?.encodings.some(e=>e.id==='FITS');
  $('#alignment-capture').disabled=busy||!data?.captureSupported||!ready||!data?.solverAvailable||!data?.indexesReady;
  $('#alignment-goto').disabled=busy||!ready||!data?.mountCommandsEnabled||!globalThis.mountControlUI?.armed||!state.target;
  $('#alignment-exposure').disabled=busy;
  if(caps){$('#alignment-exposure').min=caps.exposure.min;$('#alignment-exposure').max=caps.exposure.max;}
  $('#alignment-preview').disabled=!r;$('#alignment-center').disabled=!r;
  $('#alignment-result').hidden=!r;
  if(!r)return;
  $('#alignment-coordinates').textContent='Centro ICRS: AR '+AstroAtlas.formatRA(s.raDegrees/15)+' · DEC '+AstroAtlas.formatDec(s.decDegrees)+' · '+s.utc+' UTC';
  $('#alignment-metrics').textContent='Campo '+s.fieldWidthDegrees.toFixed(3)+'° × '+s.fieldHeightDegrees.toFixed(3)+'° · escala '+s.scaleXArcsec.toFixed(2)+' / '+s.scaleYArcsec.toFixed(2)+'″/px · eixo +Y FITS '+s.fitsYPositionAngleDegrees.toFixed(2)+'° a leste do norte.';
  $('#alignment-result-path').textContent=r.path;
  $('#alignment-offset').textContent=c?'Alvo '+c.target.name+': distância '+c.separationArcsec.toFixed(1)+'″ · '+(c.withinTolerance?'dentro':'fora')+' da tolerância de '+c.toleranceArcsec+'″ NESTE ARQUIVO.':'Sem comparação com alvo nesta resolução.';
  $('#alignment-directions').textContent=c?'Vetor do centro ao alvo: leste '+c.eastArcsec.toFixed(1)+'″ · norte '+c.northArcsec.toFixed(1)+'″. Valores celestes; não são instruções de motor.':'';
  $('#alignment-plot').hidden=!c;
  if(c){
   const range=Math.max(60,c.separationArcsec*1.15,c.toleranceArcsec*1.15),scale=76/range;
   const x=100-c.eastArcsec*scale,y=100-c.northArcsec*scale;
   $('#alignment-plot-target').setAttribute('cx',x);$('#alignment-plot-target').setAttribute('cy',y);
   $('#alignment-plot-line').setAttribute('x2',x);$('#alignment-plot-line').setAttribute('y2',y);
   $('#alignment-plot-tolerance').setAttribute('r',c.toleranceArcsec*scale);
   $('#alignment-plot-caption').textContent='Diagrama celeste · centro da foto no cruzamento · ponto verde é o alvo · raio externo '+range.toFixed(0)+'″. Não representa orientação da tela.';
  }
 }
 function open(){
  utility('Plate Solve · campo real',
   '<div id="alignment-panel"><p class="profile-notice">Resolver arquivo não move equipamentos. Capturar e resolver dispara uma foto REAL. GoTo e centralizar também MOVIMENTA a montagem habilitada.</p>'+
   '<p id="alignment-status" role="status"></p><label>Arquivo FITS<input id="alignment-path" maxlength="1024" placeholder="Selecione em Arquivos"></label>'+
   '<div class="capture-actions"><button id="alignment-last">Último FITS da sessão</button><button id="alignment-files">Abrir arquivos</button></div>'+
   '<p id="alignment-target"></p><div class="capture-grid"><label>Campo aproximado · °<input id="alignment-fov" type="number" min="0.1" max="120" step="any"></label><label>Tolerância · segundos de arco<input id="alignment-tolerance" type="number" min="1" max="3600" step="any" value="30" required></label></div>'+
   '<p class="hint">Campo sugerido pelo perfil; apague para busca cega. Índices atuais priorizam campos amplos. A comparação usa o alvo selecionado ao iniciar a resolução.</p>'+
   '<label>Exposição para resolver · s<input id="alignment-exposure" type="number" min="0.001" max="3600" step="any" required></label><div class="capture-actions"><button id="alignment-capture" class="green">Capturar e resolver · REAL</button><button id="alignment-camera">Configurar câmera</button></div><p class="hint">Uma foto Light/FITS, usando ISO/ganho da câmera. Mantém as configurações da sessão. A operação continua no Pi se o celular desconectar. Cancelar operação interrompe somente sua captura ou solução; não há nova tentativa automática.</p>'+
   '<div class="capture-actions"><button id="alignment-mount">Configurar montagem</button><button id="alignment-goto" class="green">GoTo e centralizar · REAL</button></div><p class="hint">GoTo corretivo: até 3 capturas e movimentos, medidos pelo solver. Requer câmera e montagem habilitadas, posição real informada e limites do Ekos ativos. Não constrói modelo multiponto nem envia Sync.</p>'+
   '<div class="capture-actions"><button id="alignment-solve" class="green">Resolver arquivo</button><button id="alignment-cancel">Cancelar operação</button></div>'+
   '<section id="alignment-result" hidden><h3 id="alignment-offset"></h3><p id="alignment-coordinates"></p><p id="alignment-metrics"></p><p id="alignment-directions"></p><p id="alignment-result-path" class="camera-path"></p>'+
   '<svg id="alignment-plot" viewBox="0 0 200 200" role="img" aria-label="Distância do centro da foto ao alvo" style="display:block;width:180px;height:180px;max-width:100%;margin:auto"><circle cx="100" cy="100" r="76" fill="none" stroke="#ffffff44"/><path d="M24 100H176M100 24V176" stroke="#ffffff55"/><circle id="alignment-plot-tolerance" cx="100" cy="100" r="1" fill="#00993322" stroke="#009933"/><line id="alignment-plot-line" x1="100" y1="100" x2="100" y2="100" stroke="#009933"/><circle id="alignment-plot-target" cx="100" cy="100" r="4" fill="#00cc55"/><g fill="#ddd" stroke="none" font-size="12"><text x="96" y="15">N</text><text x="8" y="104">L</text><text x="181" y="104">O</text></g></svg>'+
   '<p id="alignment-plot-caption" class="hint"></p></section><div class="capture-actions"><button id="alignment-preview">Ver imagem resolvida</button><button id="alignment-center">Centrar vista no resultado</button></div>'+
   '<p class="hint">Arquivo salvo não é telemetria atual. Dentro da tolerância de um arquivo isolado não confirma apontamento atual ou alinhamento polar. Somente GoTo e centralizar executa o ciclo corretivo.</p></div>',()=>{
    $('#utility-panel').classList.add('capture-panel');
    $('#alignment-path').value=selected;$('#alignment-fov').value=Math.min(120,F.fieldOfView(state.focal,state.camera).width).toFixed(2);
    $('#alignment-exposure').value=cameraControl.settings.exposure;
    $('#alignment-path').oninput=e=>{selected=e.target.value;render();};
    $('#alignment-last').onclick=()=>{selected=cameraControl.data?.run?.latestImage||'';render();};
    $('#alignment-files').onclick=()=>captureFilesUI.open();
    $('#alignment-solve').onclick=()=>{
     const f=$('#alignment-fov'),t=$('#alignment-tolerance');if(!f.reportValidity()||!t.reportValidity())return;
     command('solve',{path:selected,fov:f.value===''?null:f.valueAsNumber,toleranceArcsec:t.valueAsNumber,target:selectedTarget()});
    };
    $('#alignment-cancel').onclick=()=>command('cancel');
    $('#alignment-camera').onclick=()=>cameraControl.real?cameraControl.open():cameraControl.enter();
    $('#alignment-mount').onclick=()=>mountControlUI.open();
    $('#alignment-goto').onclick=()=>{
     const f=$('#alignment-fov'),t=$('#alignment-tolerance'),e=$('#alignment-exposure'),target=selectedTarget();
     if(!f.reportValidity()||!t.reportValidity()||!e.reportValidity())return;
     if(!mountControlUI.observer){toast('Informe a posição real no painel Montagem.','GOTO');return;}
     command('goto',{observer:mountControlUI.observer,attempts:3,target,fov:f.value===''?null:f.valueAsNumber,toleranceArcsec:t.valueAsNumber,
      settings:{...cameraControl.settings,camera:cameraControl.data?.camera,exposure:e.valueAsNumber,target:target?.name||'goto'}});
    };
    $('#alignment-capture').onclick=()=>{
     const f=$('#alignment-fov'),t=$('#alignment-tolerance'),e=$('#alignment-exposure');if(!f.reportValidity()||!t.reportValidity()||!e.reportValidity())return;
     const target=selectedTarget();
     command('capture',{fov:f.value===''?null:f.valueAsNumber,toleranceArcsec:t.valueAsNumber,target,
      settings:{...cameraControl.settings,camera:cameraControl.data?.camera,exposure:e.valueAsNumber,target:target?.name||cameraControl.settings.target||'plate-solve'}});
    };
    $('#alignment-preview').onclick=()=>{if(data?.result)imagePreviewUI.show(data.result.path);};
    $('#alignment-center').onclick=()=>{
     const s=data?.result?.solution;if(!s)return;
     showPlanetarium({id:'SOLVED:'+data.job,name:'Campo resolvido',designation:'Campo resolvido',ra:s.raDegrees/15,dec:s.decDegrees,frame:'ICRS',source:'astrometry.net',type:'field',aliases:[],magnitude:null});
     toast('Vista virtual centrada. Nenhum movimento enviado.','PLATE SOLVE');
    };render();refresh();
   });
  if(!timer)timer=setInterval(()=>{if(data?.state==='solving'||$('#alignment-panel')&&!$('#utility-panel').hidden)refresh();},2000);
 }
 const cameraRender=cameraControl.render.bind(cameraControl);
 cameraControl.render=function(){cameraRender();render();};
 globalThis.plateAlignmentUI={open,get active(){return data?.state==='solving';},cancel:()=>request('cancel',{}),useImage(path){selected=path;open();}};
})();

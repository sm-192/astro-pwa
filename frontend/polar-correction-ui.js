/* WCS correction overlay. Repeated exposures are explicit and stop on errors. */
'use strict';
(function(){
 let data=null,continuous=false,loopOptions=null,lastShown=0,showing=false;
 const overlay=document.createElement('div');overlay.id='polar-correction-overlay';overlay.hidden=true;
 overlay.style.cssText='position:absolute;inset:0;pointer-events:none;z-index:9;overflow:hidden';
 overlay.innerHTML='<svg viewBox="0 0 100 100" preserveAspectRatio="none" style="width:100%;height:100%"><line id="polar-correction-line" stroke="#00cc55" stroke-width="0.25"/><circle id="polar-correction-center" r="1" stroke="#fff" stroke-width="0.2" fill="none"/><circle id="polar-correction-target" r="1.2" stroke="#00dd55" stroke-width="0.3" fill="none"/></svg>';
 $('#stage').append(overlay);
 const floating=document.createElement('div');floating.id='polar-correction-tools';floating.className='glass';floating.hidden=true;
 floating.style.cssText='position:absolute;right:calc(var(--right) + 8px);bottom:40px;z-index:18;max-width:65%;font-size:11px;padding:6px';
 floating.innerHTML='<span id="polar-correction-caption"></span><button id="polar-correction-stop">Parar fotos</button><button id="polar-correction-panel">Painel polar</button>';
 $('#stage').append(floating);
 async function stop(){
  continuous=false;while(polarAlignmentUI.busy)await new Promise(r=>setTimeout(r,50));await polarAlignmentUI.command('cancel');draw();
 }
 $('#polar-correction-stop').onclick=stop;$('#polar-correction-panel').onclick=()=>polarAlignmentUI.open();
 function available(){const c=cameraControl;return c.real&&c.data?.ready&&c.data.armed&&!c.active()&&!c.data.live?.active;}
 function options(){
  const f=$('#polar-fov'),e=$('#polar-exposure');if(!e.reportValidity()||!f.reportValidity())return null;
  return {fov:f.value===''?null:f.valueAsNumber,tracking:$('#polar-refresh-tracking').value,
   settings:{...cameraControl.settings,camera:cameraControl.data?.camera,quantity:1,frameType:'LIGHT',encoding:'FITS',target:'alinhamento-polar',exposure:e.valueAsNumber}};
 }
 async function show(){
  if(!data?.refresh||showing)return;showing=true;
  try{await imagePreviewUI.show(data.refresh.path);draw();}finally{showing=false;}
 }
 function install(){
  const panel=$('#polar-panel');if(!panel||$('#polar-refresh-controls'))return;
  const controls=document.createElement('section');controls.id='polar-refresh-controls';
  controls.innerHTML='<h3>Corrigir sobre novas imagens</h3><label>Tracking REAL desde a 3ª imagem<select id="polar-refresh-tracking"><option value="sidereal">Sideral ligado</option><option value="stopped">Desligado</option></select></label><p class="hint">Informe o estado verdadeiro. Mantenha AR/DEC, câmera e tracking fixos; ajuste somente os parafusos. A referência vale por 15 minutos. Não é guiagem nem rastreamento de uma estrela.</p><button id="polar-refresh-file">Atualizar com FITS selecionado</button><button id="polar-refresh-capture">Capturar atualização · REAL</button><button id="polar-refresh-loop">Iniciar fotos de correção · REAL</button><button id="polar-refresh-view">Ver indicação sobre a imagem</button><button id="polar-refresh-stop">Parar fotos de correção</button><p id="polar-refresh-summary"></p><p class="hint">Cada atualização salva uma foto FITS e executa o solver. Fotos se repetem apenas com esta página visível e conectada, após iniciar explicitamente. Indicador verde estima o centro após correção; não é uma estrela rastreada. Refaça as três medidas para conferir a precisão.</p>';
  panel.append(controls);
  $('#polar-refresh-file').onclick=()=>{const o=options();if(o)polarAlignmentUI.command('refresh',{path:$('#polar-file').value,fov:o.fov,tracking:o.tracking});};
  $('#polar-refresh-capture').onclick=()=>{const o=options();if(o)polarAlignmentUI.command('capture-refresh',o);};
  $('#polar-refresh-loop').onclick=()=>{const o=options();if(o){loopOptions=o;continuous=true;lastShown=data?.refreshCount||0;polarAlignmentUI.command('capture-refresh',o);}};
  $('#polar-refresh-view').onclick=show;$('#polar-refresh-stop').onclick=stop;
  if(data?.refresh)$('#polar-refresh-tracking').value=data.refresh.tracking;
  render();
 }
 function render(){
  if(!$('#polar-refresh-controls'))return;
  const complete=data?.points?.length===3,busy=polarAlignmentUI.busy||data?.state==='solving';
  $('#polar-refresh-file').disabled=busy||!complete||!$('#polar-file').value;
  $('#polar-refresh-capture').disabled=busy||!complete||!available()||!data?.captureSupported;
  $('#polar-refresh-loop').disabled=busy||!complete||continuous||!available()||!data?.captureSupported;
  $('#polar-refresh-view').disabled=!data?.refresh;$('#polar-refresh-stop').disabled=!continuous&&!busy;
  $('#polar-refresh-tracking').disabled=busy||continuous||Boolean(data?.refreshCount);
  $('#polar-exposure').disabled=busy||continuous;$('#polar-fov').disabled=busy||continuous;
  $('#polar-refresh-summary').textContent=(data?.refreshCount||0)+' atualização(ões) · '+(continuous?'fotos repetidas habilitadas':'fotos repetidas paradas');
 }
 function draw(){
  const r=data?.refresh,stage=$('#stage'),visible=r&&stage.classList.contains('capture-preview-mode')&&imagePreviewUI.current===r.path;
  overlay.hidden=!visible;floating.hidden=!visible&&!continuous;if(!visible)return;
  const W=stage.clientWidth,H=stage.clientHeight,k=Math.min(W/r.width,H/r.height),ox=(W-k*r.width)/2,oy=(H-k*r.height)/2;
  overlay.querySelector('svg').setAttribute('viewBox','0 0 '+W+' '+H);
  const xy=([x,y])=>[ox+x*k,oy+y*k],a=xy(r.centerPixel),b=xy(r.targetPixel);
  for(const [id,v] of [['#polar-correction-center',a],['#polar-correction-target',b]]){$(id).setAttribute('cx',v[0]);$(id).setAttribute('cy',v[1]);}
  for(const [key,value] of [['x1',a[0]],['y1',a[1]],['x2',b[0]],['y2',b[1]]])$('#polar-correction-line').setAttribute(key,value);
  $('#polar-correction-line').setAttribute('stroke-width',1.5);
  for(const id of ['#polar-correction-center','#polar-correction-target']){$(id).setAttribute('r',7);$(id).setAttribute('stroke-width',2);}
  const inside=r.targetPixel[0]>=0&&r.targetPixel[0]<r.width&&r.targetPixel[1]>=0&&r.targetPixel[1]<r.height;
  $('#polar-correction-caption').textContent='Erro estimado '+r.result.totalErrorArcmin.toFixed(2)+'′ · destino verde '+(inside?'sobre a imagem':'fora do campo')+' · '+r.utc+' UTC';
 }
 function update(value){
  if(data?.session!==value.session)continuous=false;
  data=value;if(data.error||data.points.length!==3)continuous=false;install();render();draw();
  if(continuous&&data.refreshCount>lastShown){lastShown=data.refreshCount;show();}
 }
 function tick(){
  if(!$('#polar-state')&&!continuous){draw();return;}
  render();draw();
  if(continuous&&!polarAlignmentUI.busy&&data?.state==='complete'&&!data.error&&available()&&!document.hidden)polarAlignmentUI.command('capture-refresh',loopOptions);
 }
 new MutationObserver(install).observe($('#utility-body'),{childList:true});
 window.addEventListener('resize',draw);document.addEventListener('visibilitychange',()=>{if(document.hidden)continuous=false;});
 const previousCameraCommand=cameraControl.command.bind(cameraControl);
 cameraControl.command=function(action,...args){if(['start','live-start','release'].includes(action))continuous=false;return previousCameraCommand(action,...args);};
 const previousPlanetarium=showPlanetarium;showPlanetarium=function(...args){continuous=false;return previousPlanetarium(...args);};
 globalThis.polarCorrectionUI={update,tick,stop,pause(){continuous=false;},get continuous(){return continuous;}};
})();

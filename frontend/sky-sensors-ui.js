/* Orientação visual relativa; observador GPS real, sem comandos de equipamento. */
'use strict';
const skyObserver=new AstroSkySensors.ObserverContext();
const skySensors={enabled:false,pending:false,revision:0,tracker:new AstroSkySensors.RelativeTracker(),lastReading:0,timer:null,message:'Desativado. A orientação não comanda equipamentos.'};
function renderSensorStatus(){
 const button=$('#sky-sensors');button.classList.toggle('selected',skySensors.enabled);button.setAttribute('aria-pressed',String(skySensors.enabled));
 if($('#sensor-status'))$('#sensor-status').textContent=skySensors.message;
 if($('#sensor-start')){$('#sensor-start').disabled=skySensors.pending;$('#sensor-start').textContent=skySensors.enabled?'Desativar sensores':'Ativar orientação';}
 if($('#sensor-observer')){const s=skyObserver.snapshot();$('#sensor-observer').textContent=s.positionValid?'Observador GPS do Pi · '+(Number.isFinite(s.elevation)?'altitude 3D disponível':'altitude indisponível; referência visual 0 m')+' · hora '+(s.timeSource==='gpsd'?'GPS':'do Pi'):'Posição do Pi: sem fix GPS recente. Hora provisória do navegador.';}
}
function stopSkySensors(message='Desativado. A orientação não comanda equipamentos.'){
 skySensors.revision++;skySensors.enabled=false;skySensors.pending=false;clearTimeout(skySensors.timer);skySensors.timer=null;window.removeEventListener('deviceorientation',onSkyOrientation);skySensors.tracker.reset();skySensors.message=message;renderSensorStatus();
}
function onSkyOrientation(event){
 if(!skySensors.enabled)return;
 if(!planetariumState.active||document.hidden||$('#app').inert){stopSkySensors('Pausado ao sair da visualização ou girar para retrato.');return;}
 const pose=AstroSkySensors.devicePose(event.alpha,event.beta,event.gamma,screen.orientation?.angle||window.orientation||0);if(!pose)return;
 const now=performance.now();if(now-skySensors.lastReading<30)return;skySensors.lastReading=now;clearTimeout(skySensors.timer);
 const renderer=stellariumState.renderer;renderer.applyPose(skySensors.tracker.sample(pose,renderer.getPose()));skySensors.message='Orientação relativa ativa · sem alinhamento ou comando de montagem.';renderSensorStatus();requestSkyDraw();
}
async function startSkySensors(){
 if(typeof planningState!=='undefined'&&planningState.mode){skySensors.message='Confirme ou cancele o posicionamento antes de ativar sensores.';renderSensorStatus();return;}
 if(skySensors.enabled){stopSkySensors();return;}
 if(!window.isSecureContext){skySensors.message='O navegador exige HTTPS confiável para sensores. A prévia HTTP não permite ativá-los.';renderSensorStatus();return;}
 if(typeof DeviceOrientationEvent==='undefined'){skySensors.message='Este navegador não oferece orientação do dispositivo.';renderSensorStatus();return;}
 if(!stellariumState.active){skySensors.message='Aguarde o Stellarium iniciar.';renderSensorStatus();return;}
 const revision=++skySensors.revision;skySensors.pending=true;skySensors.message='Solicitando acesso aos sensores…';renderSensorStatus();
 try{
  if(typeof DeviceOrientationEvent.requestPermission==='function'&&await DeviceOrientationEvent.requestPermission()!=='granted')throw Error('Permissão para sensores não concedida.');
  if(revision!==skySensors.revision||!planetariumState.active)return;
  skySensors.pending=false;skySensors.enabled=true;skySensors.lastReading=0;skySensors.tracker.reset();skySensors.message='Aguardando primeira leitura. Mantenha o celular na horizontal.';window.addEventListener('deviceorientation',onSkyOrientation);skySensors.timer=setTimeout(()=>stopSkySensors('Sem leituras de orientação. Confira suporte e permissão do navegador.'),8000);renderSensorStatus();
 }catch(error){stopSkySensors(error.message);}
}
function openSkySensors(){
 utility('Orientação do céu · celular','<p class="hint">Mova a visualização com a orientação do celular. A posição vem do GPS do Pi quando válida. O giro do celular continua relativo à vista inicial, sem apontamento absoluto calibrado; não movimenta a montagem.</p><button id="sensor-start" class="green">Ativar orientação</button><button id="sensor-recenter">Recalibrar vista relativa</button><p id="sensor-status" role="status"></p><p id="sensor-observer" class="hint"></p><p class="hint">Requer navegador compatível, sensores liberados e HTTPS confiável. Funciona sem internet quando os arquivos são servidos localmente por HTTPS. Tocar no céu interrompe o modo por sensores.</p>',()=>{$('#sensor-start').addEventListener('click',startSkySensors);$('#sensor-recenter').addEventListener('click',()=>{skySensors.tracker.reset();skySensors.message='Próxima leitura será a nova referência da vista.';renderSensorStatus();});renderSensorStatus();});
}
let skyObserverSource=null;
skyObserver.subscribe(state=>{const source=state.positionValid?state.source:'unknown';if(stellariumState.active){stellariumState.renderer.applyObserver(state);if(source!==skyObserverSource)skySensors.tracker.reset();requestSkyDraw();}skyObserverSource=source;renderSensorStatus();});
$('#sky-sensors').addEventListener('click',openSkySensors);
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopSkySensors('Pausado enquanto o navegador está em segundo plano.');});

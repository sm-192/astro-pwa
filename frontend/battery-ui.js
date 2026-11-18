/* Mostra somente estado fornecido pelo MockBridge; sem Battery API do telefone. */
'use strict';
function renderBattery(snapshot){
 const p=AstroPower.presentation(snapshot),button=$('#battery-button');
 button.style.setProperty('--battery-color',p.color);$('#battery-fill').setAttribute('width',String(p.width));
 $('#battery-percent').textContent=p.label;$('#battery-bolt').hidden=!p.charging;
 button.classList.toggle('battery-low',p.low);button.classList.toggle('battery-critical',p.critical);
 button.setAttribute('aria-label','Bateria do sistema: '+(p.percent===null?'sem sensor, carga desconhecida':p.percent+' por cento'+(p.charging?', carregando':''))+'. Simulação.');
 button.title='Bateria do sistema · SIMULAÇÃO · '+(p.percent===null?'sem sensor':p.label);
 if($('#battery-demo-level'))$('#battery-demo-level').textContent=p.label;
}
bridge.subscribeBattery(renderBattery);
$('#battery-button').addEventListener('click',()=>{
 const snapshot=bridge.getBatteryState();
 utility('Bateria do sistema · SIMULAÇÃO','<p class="hint">Ainda não há sensor conectado. Este indicador será da bateria que alimenta o sistema, não da bateria do celular.</p><label class="battery-demo-toggle"><input id="battery-demo-enabled" type="checkbox"> Demonstrar carga fictícia</label><label>Carga simulada <output id="battery-demo-level">—%</output><input id="battery-demo-range" type="range" min="0" max="100" step="1" value="70"></label><label class="battery-demo-toggle"><input id="battery-demo-charging" type="checkbox"> Simular carregamento</label><p class="hint">Verde → amarelo → laranja → vermelho. Desativar retorna à carga desconhecida. Valores não são medições reais e não ficam salvos.</p>',()=>{
  const enabled=$('#battery-demo-enabled'),range=$('#battery-demo-range'),charging=$('#battery-demo-charging');
  enabled.checked=snapshot.percent!==null;range.value=snapshot.percent??70;charging.checked=snapshot.charging;
  const apply=()=>{range.disabled=!enabled.checked;charging.disabled=!enabled.checked;bridge.setBatteryDemo(enabled.checked?Number(range.value):null,charging.checked);};
  enabled.addEventListener('change',apply);range.addEventListener('input',apply);charging.addEventListener('change',apply);apply();
 });
});

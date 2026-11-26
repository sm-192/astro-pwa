/* No battery hardware yet. Unknown is not a fabricated measurement. */
'use strict';
function renderBattery(){
 const b=$('#battery-button');$('#battery-percent').textContent='\u2014%';$('#battery-fill').setAttribute('width','0');$('#battery-bolt').hidden=true;
 b.style.setProperty('--battery-color','#9b9b9b');b.setAttribute('aria-label','Bateria do sistema: sensor indisponivel');b.title='Sem sensor de bateria do sistema';
 if(b.querySelector('small'))b.querySelector('small').textContent='';
}
renderBattery();
$('#battery-button').addEventListener('click',()=>utility('Bateria do sistema','<p>Sensor de bateria ainda nao conectado ou integrado. A carga permanece desconhecida. A PWA nao usa a bateria do celular.</p>'));

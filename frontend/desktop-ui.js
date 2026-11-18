/* Apenas atalho para o Manager existente; nunca conecta VNC automaticamente. */
'use strict';
function desktopAddress(value){const u=new URL(value);if(!['http:','https:'].includes(u.protocol)||u.username||u.password)throw Error('Use endereço HTTP/HTTPS sem credenciais.');return u.href;}
function openDesktopAccess(){
 let saved=location.protocol.startsWith('http')&&location.pathname.startsWith('/pwa/')&&location.port!=='8766'?location.origin+'/':'http://astroberry.local/';
 try{saved=desktopAddress(localStorage.getItem('astroberry.pwa.desktop-url.v1')||saved);}catch{}
 utility('Desktop / VNC do Astroberry','<p>Abre o Astroberry Manager em outra aba. Faça login se solicitado e selecione Desktop no dock do Astroberry.</p><p class="hint">Este acesso é ao desktop real, fora da simulação da PWA. A PWA permanece aberta.</p><label>Endereço do Astroberry<input id="desktop-url" type="url" inputmode="url" autocomplete="off"></label><a id="desktop-open" class="desktop-open green" target="_blank" rel="noopener noreferrer">Abrir Astroberry / Desktop</a><p id="desktop-status" role="status"></p>',()=>{
  const input=$('#desktop-url'),link=$('#desktop-open');input.value=saved;
  const validate=()=>{try{link.href=desktopAddress(input.value);link.removeAttribute('aria-disabled');$('#desktop-status').textContent='Use o endereço do Pi, não o do servidor de prévia Windows.';}catch(e){link.removeAttribute('href');link.setAttribute('aria-disabled','true');$('#desktop-status').textContent=e.message;}};
  input.addEventListener('input',validate);link.addEventListener('click',event=>{try{const url=desktopAddress(input.value);try{localStorage.setItem('astroberry.pwa.desktop-url.v1',url);}catch{}}catch{event.preventDefault();}});validate();
 });
}
$('#desktop-button').addEventListener('click',openDesktopAccess);

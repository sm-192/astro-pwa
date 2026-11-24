/* Read-only downloads from capture root. ZIPs stream directly to the browser. */
'use strict';
(function(){
 let current='',revision=0,selected=new Set();
 function endpoint(action='',paths=[]){
  const url=new URL('bridge/files'+action,location.href);
  if(url.origin!==location.origin||!url.pathname.startsWith('/pwa/bridge/files'))throw Error('Endereço de arquivos inválido.');
  for(const path of paths)url.searchParams.append('path',path);
  return url;
 }
 function download(paths){
  if(!paths.length)return;
  const url=endpoint('/archive',paths);if(url.href.length>15000){toast('Selecione menos itens ou baixe a pasta inteira.','ARQUIVOS');return;}
  const a=document.createElement('a');a.href=url.href;a.download='astroberry-capturas.zip';a.click();
 }
 async function load(path){
  const id=++revision;selected.clear();
  if(!$('#files-list'))return;
  $('#files-status').textContent='Lendo pastas de captura…';$('#files-selection').disabled=true;$('#files-folder').disabled=true;
  try{
   const r=await fetch(endpoint('',[path]),{method:'GET',cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(10000)}),data=await r.json();
   if(!r.ok)throw Error(data.error==='folder-unavailable'?'Pasta indisponível.':'Não foi possível ler as capturas.');
   if(id!==revision||!$('#files-list'))return;
   current=data.path;$('#files-path').textContent='~/'+data.root+'/'+current;
   $('#files-folder').disabled=!data.entries.length;
   $('#files-parent').disabled=!current;$('#files-list').replaceChildren();
   for(const entry of data.entries){
    const row=document.createElement('div');row.className='file-row';
    const checkbox=document.createElement('input');checkbox.type='checkbox';checkbox.disabled=entry.busy;checkbox.setAttribute('aria-label','Selecionar '+entry.name);
    checkbox.onchange=()=>{checkbox.checked?selected.add(entry.path):selected.delete(entry.path);$('#files-selection').disabled=!selected.size;};
    const name=document.createElement(entry.kind==='directory'?'button':'a');name.textContent=(entry.kind==='directory'?'▸ ':'')+entry.name;name.className='file-name';
    if(entry.kind==='directory'){name.type='button';name.onclick=()=>load(entry.path);}
    else{name.href=endpoint('/download',[entry.path]);name.download=entry.name;if(entry.busy){name.removeAttribute('href');name.setAttribute('aria-disabled','true');}}
    const meta=document.createElement('small');meta.textContent=entry.busy?'Em captura':entry.kind==='directory'?'Pasta':(entry.size/1048576).toLocaleString('pt-BR',{maximumFractionDigits:2})+' MiB';
    row.append(checkbox,name,meta);$('#files-list').append(row);
   }
   $('#files-status').textContent=data.entries.length?data.entries.length+' itens · toque no nome para abrir ou baixar.':'Nenhuma captura nesta pasta.';
  }catch(error){if(id===revision&&$('#files-status'))$('#files-status').textContent=error.name==='TimeoutError'?'A leitura não respondeu. Tente atualizar.':error.message;}
 }
 function open(){
  utility('Arquivos de captura',
   '<p class="hint">Transferências locais pelo navegador · Pi → celular ou computador. Somente leitura.</p><p class="camera-path" id="files-path"></p>'+
   '<div class="files-actions"><button id="files-parent">Subir</button><button id="files-refresh">Atualizar</button><button id="files-folder" class="green">Baixar pasta ZIP</button><button id="files-selection" disabled>Baixar selecionados</button></div>'+
   '<p id="files-status" role="status"></p><div id="files-list" class="files-list"></div><p class="hint">Arquivos da captura ativa ficam fora do ZIP. O ZIP é transmitido diretamente, sem criar uma cópia no Pi. Capturas anteriores são preservadas; não há exclusão, upload ou acesso ao restante do sistema.</p>',()=>{
    $('#utility-panel').classList.add('files-panel');
    $('#files-parent').onclick=()=>load(current.split('/').slice(0,-1).join('/'));$('#files-refresh').onclick=()=>load(current);
    $('#files-folder').onclick=()=>download([current]);$('#files-selection').onclick=()=>download([...selected]);load(current);
   });
 }
 $('#files-button').addEventListener('click',open);
 globalThis.captureFilesUI={open};
})();

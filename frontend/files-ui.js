/* Read-only downloads from capture root. ZIPs stream directly to the browser. */
'use strict';
(function(){
 let current='',revision=0,selected=new Set();
 let directories=new Map();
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
 function readDirectory(path){
  if(!directories.has(path))directories.set(path,(async()=>{
   const r=await fetch(endpoint('',[path]),{method:'GET',cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(10000)}),data=await r.json();
   if(!r.ok)throw Error(data.error==='folder-unavailable'?'Pasta indisponível.':'Não foi possível ler as capturas.');
   return data;
  })().catch(error=>{directories.delete(path);throw error;}));
  return directories.get(path);
 }
 function inspect(entry){
  $('#files-detail').hidden=false;
  $('#files-detail-title').textContent=entry.name;
  $('#files-detail-path').textContent='~/Astroberry-Capturas/'+entry.path;
  $('#files-detail-info').textContent=entry.size.toLocaleString('pt-BR')+' bytes · '+new Date(entry.modified).toLocaleString('pt-BR')+(entry.busy?' · Em captura':'');
  const link=$('#files-detail-download');link.href=endpoint('/download',[entry.path]);link.download=entry.name;link.hidden=entry.busy;
  $('#files-detail-preview').hidden=!/\.(fits?|fts|cr2|cr3|nef|arw|dng|raf|orf|rw2|pef|raw|jpe?g|png|tiff?)$/i.test(entry.name);
  $('#files-detail-preview').onclick=()=>globalThis.imagePreviewUI?.show(entry.path);
  $('#files-detail-polar').hidden=!/\.(fits?|fts)$/i.test(entry.name);
  $('#files-detail-polar').onclick=()=>globalThis.polarAlignmentUI?.useImage(entry.path);
  $('#files-detail-solve').hidden=!/\.(fits?|fts)$/i.test(entry.name);
  $('#files-detail-solve').onclick=()=>globalThis.plateAlignmentUI?.useImage(entry.path);
 }
 async function buildTree(){
  const host=$('#files-tree');if(!host)return;host.replaceChildren();
  const root=document.createElement('details'),summary=document.createElement('summary'),children=document.createElement('div');
  summary.textContent='Astroberry-Capturas';summary.dataset.path='';root.append(summary,children);host.append(root);
  function branch(entry,parent){
   const node=document.createElement('details'),label=document.createElement('summary'),body=document.createElement('div');
   label.textContent=entry.name;label.dataset.path=entry.path;node.append(label,body);parent.append(node);
   let loaded=false;
   node.addEventListener('toggle',async()=>{
    if(!node.open)return;
    load(entry.path);
    if(loaded)return;loaded=true;body.textContent='Lendo…';
    try{
     const data=await readDirectory(entry.path);if(!node.isConnected)return;body.replaceChildren();
     const folders=data.entries.filter(e=>e.kind==='directory');for(const folder of folders)branch(folder,body);
     if(!folders.length){const note=document.createElement('small');note.textContent='Sem subpastas · arquivos listados abaixo';body.append(note);}
    }catch(error){body.textContent=error.message;loaded=false;}
   });
  }
  let loaded=false;
  root.addEventListener('toggle',async()=>{
   if(!root.open)return;load('');if(loaded)return;loaded=true;children.textContent='Lendo…';
   try{
    const data=await readDirectory('');if(!host.isConnected)return;children.replaceChildren();
    const folders=data.entries.filter(e=>e.kind==='directory');for(const folder of folders)branch(folder,children);
    if(!folders.length){const note=document.createElement('small');note.textContent='Nenhuma pasta de captura criada ainda.';children.append(note);}
   }catch(error){children.textContent=error.message;loaded=false;}
  });
  root.open=true;
 }
 async function load(path){
  const id=++revision;selected.clear();
  if(!$('#files-list'))return;
  $('#files-status').textContent='Lendo pastas de captura…';$('#files-selection').disabled=true;$('#files-folder').disabled=true;
  try{
   const data=await readDirectory(path);
   if(id!==revision||!$('#files-list'))return;
   current=data.path;$('#files-path').textContent='~/'+data.root+'/'+current;
   $('#files-detail').hidden=true;
   for(const item of document.querySelectorAll('#files-tree summary'))item.dataset.current=String(item.dataset.path===current);
   $('#files-folder').disabled=!data.entries.length;
   $('#files-parent').disabled=!current;$('#files-list').replaceChildren();
   for(const entry of data.entries){
    const row=document.createElement('div');row.className='file-row';
    const checkbox=document.createElement('input');checkbox.type='checkbox';checkbox.disabled=entry.busy;checkbox.setAttribute('aria-label','Selecionar '+entry.name);
    checkbox.onchange=()=>{checkbox.checked?selected.add(entry.path):selected.delete(entry.path);$('#files-selection').disabled=!selected.size;};
    const name=document.createElement('button');name.type='button';name.textContent=(entry.kind==='directory'?'▸ ':'')+entry.name;name.className='file-name';
    if(entry.kind==='directory'){name.type='button';name.onclick=()=>load(entry.path);}
    else{name.onclick=()=>inspect(entry);name.setAttribute('aria-label','Ver detalhes de '+entry.name);}
    const meta=document.createElement('small');meta.textContent=entry.busy?'Em captura':entry.kind==='directory'?'Pasta':(entry.size/1048576).toLocaleString('pt-BR',{maximumFractionDigits:2})+' MiB';
    row.append(checkbox,name,meta);$('#files-list').append(row);
   }
   $('#files-status').textContent=data.entries.length?data.entries.length+' itens · toque na pasta para abrir ou no arquivo para ver detalhes.':'Nenhuma captura nesta pasta.';
  }catch(error){if(id===revision&&$('#files-status'))$('#files-status').textContent=error.name==='TimeoutError'?'A leitura não respondeu. Tente atualizar.':error.message;}
 }
 function open(){
  directories=new Map();
  utility('Arquivos de captura',
   '<p class="hint">Expanda as pastas para navegar. Toque em um arquivo para ver seus detalhes.</p><div id="files-tree" class="files-tree" aria-label="Estrutura das pastas de captura"></div><p class="camera-path" id="files-path"></p>'+
   '<div class="files-actions"><button id="files-parent">Subir</button><button id="files-refresh">Atualizar</button><button id="files-folder" class="green">Baixar pasta ZIP</button><button id="files-selection" disabled>Baixar selecionados</button></div>'+
   '<p id="files-status" role="status"></p><div id="files-list" class="files-list"></div><section id="files-detail" class="file-detail" aria-labelledby="files-detail-title" hidden><h4 id="files-detail-title"></h4><p id="files-detail-path" class="camera-path"></p><p id="files-detail-info"></p><button id="files-detail-preview">Visualizar imagem</button><button id="files-detail-solve">Plate Solve</button><button id="files-detail-polar">Usar no alinhamento polar</button><a id="files-detail-download" class="green">Baixar arquivo original</a></section><p class="hint">Arquivos da captura ativa ficam fora do ZIP. Somente leitura, sem excluir ou mover capturas.</p>',()=>{
    $('#utility-panel').classList.add('files-panel');
    $('#files-parent').onclick=()=>load(current.split('/').slice(0,-1).join('/'));$('#files-refresh').onclick=()=>{directories.clear();buildTree();};
    $('#files-folder').onclick=()=>download([current]);$('#files-selection').onclick=()=>download([...selected]);buildTree();
   });
 }
 $('#files-button').addEventListener('click',open);
 globalThis.captureFilesUI={open};
})();

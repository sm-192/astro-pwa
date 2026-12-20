/* Read-only capture browser. Opening folders never downloads files. */
'use strict';
(function(){
 let current='',generation=0,directories=new Map(),nodes=new Map(),selected=new Set(),expanded=new Set(['']);
 function endpoint(action='',paths=[]){
  const url=new URL('bridge/files'+action,location.href);
  if(url.origin!==location.origin||!url.pathname.startsWith('/pwa/bridge/files'))throw Error('Endereço de arquivos inválido.');
  for(const path of paths)url.searchParams.append('path',path);return url;
 }
 function download(paths){
  paths=paths.filter(path=>!paths.some(parent=>parent!==path&&(!parent||path.startsWith(parent+'/'))));
  if(!paths.length)return;const url=endpoint('/archive',paths);
  if(url.href.length>15000){toast('Selecione menos itens.','ARQUIVOS');return;}
  const a=document.createElement('a');a.href=url.href;a.download='astroberry-capturas.zip';a.click();
 }
 function readDirectory(path){
  const cache=directories;
  if(!cache.has(path))cache.set(path,(async()=>{
   const response=await fetch(endpoint('',[path]),{method:'GET',cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(10000)});
   const data=await response.json();
   if(!response.ok)throw Error(data.error==='folder-unavailable'?'Pasta indisponível.':'Não foi possível ler esta pasta.');
   if(!Array.isArray(data.entries))throw Error('Não foi possível ler esta pasta.');return data;
  })().catch(error=>{cache.delete(path);throw error;}));
  return cache.get(path);
 }
 function size(bytes){return Number.isFinite(bytes)?bytes<1048576?(bytes/1024).toLocaleString('pt-BR',{maximumFractionDigits:1})+' KB':(bytes/1048576).toLocaleString('pt-BR',{maximumFractionDigits:1})+' MB':'—';}
 function icon(folder){
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');svg.classList.add('file-icon');
  const p=document.createElementNS(svg.namespaceURI,'path');p.setAttribute('d',folder?'M3 7V5h6l2 2h10v13H3Z':'M5 3h9l5 5v13H5ZM14 3v6h5M8 13h8M8 17h6');svg.append(p);return svg;
 }
 function selection(){
  const button=$('#files-selection');if(!button)return;button.disabled=!selected.size;button.textContent='Baixar selecionados'+(selected.size?' ('+selected.size+')':'');
 }
 function checkbox(entry){
  const label=document.createElement('label');label.className='file-select';
  const input=document.createElement('input');input.type='checkbox';input.disabled=entry.busy;input.checked=selected.has(entry.path);input.setAttribute('aria-label','Selecionar '+entry.name);
  label.onclick=event=>event.stopPropagation();input.onchange=()=>{input.checked?selected.add(entry.path):selected.delete(entry.path);selection();};label.append(input);return label;
 }
 function inspect(entry){
  const dialog=$('#files-detail');dialog.hidden=false;
  $('#files-detail-title').textContent=entry.name;$('#files-detail-path').textContent='~/Astroberry-Capturas/'+entry.path;
  $('#files-detail-info').textContent=size(entry.size)+' · '+new Date(entry.modified).toLocaleString('pt-BR')+(entry.busy?' · Em captura':'');
  const link=$('#files-detail-download');link.href=endpoint('/download',[entry.path]);link.download=entry.name;link.hidden=entry.busy;
  $('#files-detail-preview').hidden=!/\.(fits?|fts|cr2|cr3|nef|arw|dng|raf|orf|rw2|pef|raw|jpe?g|png|tiff?)$/i.test(entry.name);$('#files-detail-preview').disabled=entry.busy;
  $('#files-detail-preview').onclick=()=>{dialog.close();globalThis.imagePreviewUI?.show(entry.path);};
  for(const [id,handler] of [['#files-detail-polar',()=>globalThis.polarAlignmentUI?.useImage(entry.path)],['#files-detail-solve',()=>globalThis.plateAlignmentUI?.useImage(entry.path)]]){
   $(id).hidden=!/\.(fits?|fts)$/i.test(entry.name);$(id).disabled=entry.busy;$(id).onclick=()=>{dialog.close();handler();};
  }
  if(!dialog.open)dialog.showModal();
 }
 function file(entry,parent){
  const row=document.createElement('div');row.className='file-row';row.dataset.path=entry.path;
  const spacer=document.createElement('span');spacer.className='file-spacer';
  const button=document.createElement('button');button.type='button';button.className='file-name';button.textContent=entry.name;button.setAttribute('aria-label','Ver detalhes de '+entry.name);button.onclick=()=>inspect(entry);
  const meta=document.createElement('span');meta.className='file-size';meta.textContent=entry.busy?'Em captura':size(entry.size);
  row.append(spacer,checkbox(entry),icon(false),button,meta);parent.append(row);
 }
 async function selectFolder(path){
  const stamp=generation;current=path;const nav=$('#files-path');if(!nav)return;nav.replaceChildren();
  let prefix='';for(const [i,part] of ['Capturas',...path.split('/').filter(Boolean)].entries()){
   if(i)prefix+=(prefix?'/':'')+part;
   const value=prefix,button=document.createElement('button');button.type='button';button.textContent=part;button.onclick=()=>navigate(value);nav.append(button);
  }
  for(const [name,item] of nodes)item.label.dataset.current=String(name===path);
  $('#files-parent').disabled=!path;$('#files-folder').disabled=true;$('#files-status').textContent='';
  try{const data=await readDirectory(path);if(stamp===generation&&current===path&&$('#files-folder'))$('#files-folder').disabled=!data.entries.some(entry=>!entry.busy);}
  catch(error){if(stamp===generation&&current===path&&$('#files-status'))$('#files-status').textContent=error.message;}
 }
 async function navigate(path){
  let prefix='';for(const part of ['',...path.split('/').filter(Boolean)]){
   if(part)prefix+=(prefix?'/':'')+part;const item=nodes.get(prefix);if(item){item.node.open=true;await item.load();}
  }
  await selectFolder(path);nodes.get(path)?.label.scrollIntoView({block:'nearest'});
 }
 function buildTree(){
  const host=$('#files-tree');if(!host)return;const stamp=++generation;nodes=new Map();host.replaceChildren();
  function branch(entry,parent,root=false){
   const node=document.createElement('details'),label=document.createElement('summary'),body=document.createElement('div'),name=document.createElement('span');
   label.className='file-folder';label.dataset.path=entry.path;label.dataset.current=String(entry.path===current);name.className='file-folder-name';name.textContent=entry.name;
   const check=root?document.createElement('span'):checkbox(entry);label.append(check,icon(true),name);node.append(label,body);parent.append(node);
   let loaded=false,loading=null;
   async function load(){
    if(loaded)return;if(loading)return loading;
    body.className='file-children';body.textContent='';const state=document.createElement('p');state.className='file-state';state.textContent='Lendo…';body.append(state);
    loading=(async()=>{
     try{
      const data=await readDirectory(entry.path);if(stamp!==generation||!node.isConnected)return;body.replaceChildren();
      for(const child of data.entries)child.kind==='directory'?branch(child,body):file(child,body);
      if(!data.entries.length){state.textContent='Pasta vazia';body.append(state);}loaded=true;
      if(entry.path===current&&node.open&&data.entries.length)body.firstElementChild?.scrollIntoView({block:'nearest'});
     }catch(error){
      if(stamp!==generation||!node.isConnected)return;state.textContent=error.message;body.replaceChildren(state);
      const retry=document.createElement('button');retry.type='button';retry.className='file-retry';retry.textContent='Tentar novamente';retry.onclick=()=>{selectFolder(entry.path);load();};body.append(retry);
     }finally{loading=null;}
    })();return loading;
   }
   nodes.set(entry.path,{node,label,load});label.addEventListener('click',()=>selectFolder(entry.path));
   node.addEventListener('toggle',()=>{if(stamp!==generation||!node.isConnected)return;if(node.open){expanded.add(entry.path);load();}else expanded.delete(entry.path);});
   node.open=root||expanded.has(entry.path);
  }
  branch({path:'',name:'Capturas'},host,true);selectFolder(current);
 }
 function open(){
  current='';selected=new Set();directories=new Map();expanded=new Set(['']);
  utility('Arquivos de captura',
   '<div class="files-navigation"><button id="files-parent" type="button" aria-label="Pasta acima">↑</button><nav id="files-path" aria-label="Caminho da pasta"></nav><button id="files-refresh" type="button" aria-label="Atualizar pastas">↻</button></div>'+
   '<div class="files-actions"><button id="files-folder" class="green" disabled>Baixar pasta ZIP</button><button id="files-selection" disabled>Baixar selecionados</button></div><p id="files-status" role="status"></p>'+
   '<div id="files-tree" class="files-tree" aria-label="Pastas e arquivos de captura"></div>'+
   '<dialog id="files-detail" class="file-detail power-dialog" aria-labelledby="files-detail-title" hidden><button id="files-detail-close" type="button" aria-label="Fechar detalhes">×</button><h2 id="files-detail-title"></h2><p id="files-detail-path" class="camera-path"></p><p id="files-detail-info"></p><div class="file-detail-actions"><button id="files-detail-preview">Visualizar imagem</button><button id="files-detail-solve">Plate Solve</button><button id="files-detail-polar">Alinhamento polar</button><a id="files-detail-download" class="green">Baixar original</a></div></dialog>',()=>{
    $('#utility-panel').classList.add('files-panel');
    $('#files-parent').onclick=()=>navigate(current.split('/').slice(0,-1).join('/'));
    $('#files-refresh').onclick=()=>{selected.clear();selection();directories.clear();buildTree();};
    $('#files-folder').onclick=()=>download([current]);$('#files-selection').onclick=()=>download([...selected]);
    const detail=$('#files-detail');$('#files-detail-close').onclick=()=>detail.close();detail.addEventListener('close',()=>{detail.hidden=true;});buildTree();
   });
 }
 $('#files-button').addEventListener('click',open);globalThis.captureFilesUI={open};
})();

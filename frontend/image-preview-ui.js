/* Saved FITS/RAW/JPEG photos, rendered by the Pi. Never substitutes demo frames. */
'use strict';
(function(){
 const camera=cameraControl;
 const image=document.createElement('img');image.id='capture-preview-image';image.hidden=true;image.alt='Prévia de uma exposição real salva no Pi';$('#stage').append(image);
 const bar=document.createElement('div');bar.id='capture-preview-bar';bar.className='capture-preview-bar glass';bar.hidden=true;
 bar.innerHTML='<button id="capture-preview-sky">Planetário</button><button id="capture-preview-stretch" aria-pressed="true">Auto stretch</button><span id="capture-preview-name"></span><svg id="capture-preview-hist" viewBox="0 0 128 40" role="img" aria-label="Histograma real da prévia"><polyline fill="none" stroke="currentColor" stroke-width="1"/></svg>';
 $('#stage').append(bar);
 let current=null,stretch='auto',blobURL=null,generation=0,automatic=false,lastSeen=null;
 const messages={'capture-writing':'O frame ainda está sendo gravado. Aguarde a conclusão.',
  'image-format-unsupported':'Este formato ainda não tem prévia. O original pode ser baixado.',
  'image-decode-failed':'Não foi possível interpretar esta imagem.', 'image-too-large':'Imagem acima do limite de prévia.'};
 async function show(path){
  const id=++generation;
  toast('Preparando prévia no Pi…','IMAGEM REAL');
  try{
   if(camera.data?.live?.owned)await camera.command('live-stop');
   const url=new URL('bridge/files/image-info',location.href);if(url.origin!==location.origin)throw Error();
   url.searchParams.set('path',path);url.searchParams.set('stretch',stretch);
   const info=await fetch(url,{method:'GET',cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(25000)});
   const meta=await info.json();if(!info.ok)throw Error(messages[meta.error]||'Prévia indisponível. Confira o arquivo no Pi.');
   url.pathname=url.pathname.replace('/image-info','/preview');
   const response=await fetch(url,{method:'GET',cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(25000)});
   if(!response.ok||!response.headers.get('Content-Type')?.startsWith('image/jpeg'))throw Error('Prévia indisponível.');
   const blob=await response.blob();if(id!==generation)return;
   liveViewUI.clear();leavePlanetarium();$('#stage').classList.add('capture-preview-mode');$('#utility-panel').hidden=true;
   const old=blobURL;blobURL=URL.createObjectURL(blob);image.src=blobURL;image.hidden=false;if(old)URL.revokeObjectURL(old);
   current=path;bar.hidden=false;$('#demo-label').hidden=true;$('#image-source').textContent='EXPOSIÇÃO REAL · '+meta.name;
   $('#capture-preview-name').textContent=meta.name+' · '+meta.width+'×'+meta.height+(meta.bayer?' · prévia Bayer 2×2':'');
   $('#capture-preview-stretch').disabled=!['FITS','FIT','FTS','CR2','CR3','NEF','ARW','DNG','RAF','ORF','RW2','PEF','RAW'].includes(meta.format);
   const max=Math.max(1,...meta.histogram);$('#capture-preview-hist polyline').setAttribute('points',meta.histogram.map((n,i)=>i*2+','+(39-38*Math.log1p(n)/Math.log1p(max))).join(' '));
  }catch(error){if(id===generation)toast(error.message||'Prévia indisponível.','IMAGEM REAL');}
 }
 function clear(){generation++;image.hidden=true;bar.hidden=true;$('#stage').classList.remove('capture-preview-mode');if(blobURL)URL.revokeObjectURL(blobURL);blobURL=null;}
 $('#capture-preview-sky').onclick=()=>{automatic=false;clear();showPlanetarium();};
 $('#capture-preview-stretch').onclick=()=>{stretch=stretch==='auto'?'linear':'auto';$('#capture-preview-stretch').setAttribute('aria-pressed',String(stretch==='auto'));if(current)show(current);};
 const render=camera.render.bind(camera),open=camera.open.bind(camera);
 const command=camera.command.bind(camera);
 camera.command=function(action,...args){if(action==='live-start'&&$('#stage').classList.contains('capture-preview-mode')){clear();showPlanetarium();}return command(action,...args);};
 camera.render=function(){
  render();
  const path=this.data?.run?.latestImage;
  if($('#real-camera-last-image'))$('#real-camera-last-image').disabled=!path;
  if(this.real&&path&&path!==lastSeen){lastSeen=path;if(automatic&&!planetariumState.active)show(path);}
 };
 camera.open=function(){
  open();if(!$('#real-camera-form'))return;
  const panel=document.createElement('div');panel.className='capture-photo-actions';
  panel.innerHTML='<button id="real-camera-last-image">Visualizar última exposição</button><label><input id="real-camera-auto-image" type="checkbox">Atualizar a foto enquanto visualizo</label>';
  $('#real-camera-form').before(panel);$('#real-camera-last-image').onclick=()=>{const path=this.data?.run?.latestImage;if(path)show(path);};
  $('#real-camera-auto-image').checked=automatic;$('#real-camera-auto-image').onchange=e=>automatic=e.target.checked;this.render();
 };
 globalThis.imagePreviewUI={show,clear,get current(){return current;}};
})();

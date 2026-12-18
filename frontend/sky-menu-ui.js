/* Collapsible planetarium tools. Composing and searching never send commands. */
'use strict';
(function(){
 const toolbar=$('#sky-toolbar');toolbar.setAttribute('aria-hidden','true');
 const search=document.createElement('section');search.id='sky-search-panel';search.className='sky-search-panel glass';search.hidden=true;
 search.setAttribute('aria-label','Buscar no planetário');
 search.innerHTML='<div class="panel-head"><strong>Buscar objeto</strong><button id="sky-search-close" type="button" aria-label="Fechar busca">×</button></div>';
 search.append($('.sky-search-wrap'),$('#sky-search-results'));$('#stage').append(search);
 function closeSearch(){search.hidden=true;$('#sky-search-results').hidden=true;}
 function openSearch(){
  if(!planetariumState.active)showPlanetarium();
  $('#utility-panel').hidden=true;closeFraming();search.hidden=false;$('#sky-search').focus();skySearch();
 }
 $('#sky-search-close').onclick=closeSearch;
 $('#sky-search-results').addEventListener('click',event=>{if(event.target.closest('button'))queueMicrotask(closeSearch);});
 document.addEventListener('keydown',event=>{if(event.key==='Escape'&&!search.hidden){closeSearch();$('#atlas-button').focus();}});
 $('#stage').addEventListener('pointerdown',event=>{if(!search.hidden&&!search.contains(event.target))closeSearch();},true);
 function open(){
  closeSearch();if(!planetariumState.active)showPlanetarium();
  utility('Planetário','<div class="sky-menu-grid">'+[
   ['search','Buscar objeto'],['catalog','Catálogo completo'],['layers','Camadas do céu'],['time','Data e hora'],['sensors','Sensores do celular']
  ].map(([id,label])=>'<button type="button" id="sky-menu-'+id+'">'+label+'</button>').join('')+'</div>',()=>{
   $('#sky-menu-search').onclick=openSearch;
   for(const id of ['catalog','layers','time','sensors'])$('#sky-menu-'+id).onclick=()=>{closeSearch();$('#sky-'+id).click();};
  });
 }
 const composition=document.createElement('div');composition.className='composition-actions';
 composition.innerHTML='<button id="frame-compose" type="button">Ajustar composição</button><button id="frame-point" type="button">Apontar para este enquadramento</button>';
 $('.rotation-actions').before(composition);
 $('#frame-compose').onclick=()=>{closeSearch();beginPlanning('field');};
 $('#frame-point').onclick=()=>$('#sky-plan-goto').click();
 $('#mosaic-place').textContent='Ajustar grade';
 globalThis.skyMenuUI={open,openSearch,closeSearch};
})();

/* Atlas offline: catálogo real local, operações de montagem exclusivamente simuladas. */
'use strict';
const atlasCatalog=new AstroAtlas.Catalog({...AstroAtlasCatalog,objects:[...AstroAtlasCatalog.objects,...AstroSkyData.namedStars]});
const targetSession=new AstroAtlas.TargetSession(atlasCatalog,()=>bridge.sequence.active);
let atlasQuery='',atlasFilter='',atlasPreviewId=null,atlasRefresh=null;
function renderSessionTarget(){
 const selected=targetSession.selected,pointed=targetSession.pointed;
 state.target=selected?{...selected}:null;
 $('#session-target').hidden=!selected;
 $('#session-target').textContent=selected?'Alvo da sessão: '+selected.designation+' · '+selected.name:'';
 $('#session-target').title=selected?'Selecionado no catálogo; sem imagem ou telemetria real.':'';
 if(selected)$('#target').value=selected.designation;
 $('#mount-ra').value=pointed?AstroAtlas.formatRA(pointed.ra):'—';
 $('#mount-dec').value=pointed?AstroAtlas.formatDec(pointed.dec):'—';
 $('#target-coordinate-info').textContent=selected?'AR '+AstroAtlas.formatRA(selected.ra)+' · DEC '+AstroAtlas.formatDec(selected.dec):'Nenhum alvo selecionado no Atlas.';
 if($('#capture-session-target'))$('#capture-session-target').textContent=selected?'Alvo da sessão: '+selected.designation+' · '+selected.name:'Alvo da sessão: não definido.';
 if(atlasRefresh&&$('#atlas-search'))atlasRefresh();
 if(typeof updatePlanetariumTarget==='function' && typeof planetariumState!=='undefined')updatePlanetariumTarget();
}
function selectSessionTarget(id){
 try{targetSession.select(id);renderSessionTarget();toast('Alvo da sessão selecionado no catálogo. Nenhum movimento enviado.');return true;}
 catch(error){toast(error.message);return false;}
}
async function simulateTargetGoto(id=targetSession.selected?.id){
 if(typeof planningState!=='undefined'&&planningState.mode){toast('Confirme ou cancele o posicionamento primeiro.');return false;}
 if(!id){toast('Selecione um alvo no Atlas primeiro.');return false;}
 if(targetSession.selected?.id!==id&&!selectSessionTarget(id))return false;
 try{
  const task=targetSession.goto(bridge);renderSessionTarget();
  await task;renderSessionTarget();if(typeof planetariumState!=='undefined'&&planetariumState.active)centerPlanetariumTarget(targetSession.selected);toast('GoTo simulado concluído. Montagem real não conectada.');return true;
 }catch(error){renderSessionTarget();toast(error.message);return false;}
}
function simulateMountGoto(query){
 const record=atlasCatalog.resolve(query);
 if(!record){openAtlas(query);toast('Escolha um alvo do catálogo local para simular o GoTo.');return;}
 simulateTargetGoto(record.id);
}
function openAtlas(query){
 if(typeof query==='string')atlasQuery=query;
 utility('Atlas offline','<div class="atlas-layout"><div class="atlas-search-column"><label class="atlas-search-label">Buscar alvo<input id="atlas-search" type="search" maxlength="80" placeholder="M42, IC 4604, Órion…" autocomplete="off"></label>'+ 
  '<div class="atlas-filter-row"><select id="atlas-filter" aria-label="Filtrar tipos"><option value="">Todos os tipos</option><option value="galaxy">Galáxias</option><option value="nebula">Nebulosas</option><option value="cluster">Aglomerados</option><option value="star">Estrelas</option></select><span id="atlas-count"></span></div>'+ 
  '<div class="atlas-shortcuts"><button type="button" data-atlas-query="M42">M42</button><button type="button" data-atlas-query="M31">M31</button><button type="button" data-atlas-query="Carina">Carina</button><button type="button" data-atlas-query="Rho Ophiuchi">Rho Oph</button></div>'+ 
  '<div class="atlas-results" id="atlas-results" role="list" aria-label="Resultados do catálogo"></div><small class="atlas-source" id="atlas-source"></small></div>'+ 
  '<div class="atlas-detail-column"><canvas id="atlas-map" width="640" height="180" aria-label="Mapa equatorial esquemático de objetos do catálogo, sem horizonte"></canvas>'+ 
  '<h3 id="atlas-object-name"></h3><p id="atlas-object-info"></p><div class="atlas-coordinate-row"><span id="atlas-ra"></span><span id="atlas-dec"></span></div>'+ 
  '<p class="atlas-disclaimer">Coordenadas do catálogo, sem transformação para a data atual. GoTo e apontamento apenas simulados.</p>'+ 
  '<div class="atlas-actions"><button id="atlas-use" class="green">Selecionar</button><button id="atlas-goto">GoTo simulado</button><button id="atlas-frame">Enquadrar</button></div>'+ 
  '<p id="atlas-status" role="status"></p><small>Mapa equatorial sem horizonte/visibilidade local. A foto de demonstração não representa o alvo selecionado.</small></div></div>',()=>{
   $('#utility-panel').classList.add('atlas-panel');
   const input=$('#atlas-search'),filter=$('#atlas-filter'),results=$('#atlas-results'),canvas=$('#atlas-map');
   input.value=atlasQuery;filter.value=atlasFilter;
   $('#atlas-source').textContent=atlasCatalog.records.length.toLocaleString('pt-BR')+' objetos · d3-celestial local · BSD-3-Clause';
   let preview=atlasCatalog.get(atlasPreviewId)||atlasCatalog.get(targetSession.selected?.id),visible=[];
   function drawMap(){
    const ctx=canvas.getContext('2d');if(!ctx)return;
    const W=canvas.width,H=canvas.height,pad=22;
    const xy=r=>({x:pad+(24-r.ra)/24*(W-2*pad),y:10+(90-r.dec)/180*(H-30)});
    ctx.fillStyle='#090d10';ctx.fillRect(0,0,W,H);ctx.strokeStyle='#ffffff16';ctx.lineWidth=1;ctx.fillStyle='#9ca8ac';ctx.font='11px sans-serif';
    for(let ra=0;ra<=24;ra+=6){const x=pad+(24-ra)/24*(W-2*pad);ctx.beginPath();ctx.moveTo(x,8);ctx.lineTo(x,H-20);ctx.stroke();ctx.fillText(ra+'h',x-8,H-5);}
    for(const dec of [-60,0,60]){const y=10+(90-dec)/180*(H-30);ctx.beginPath();ctx.moveTo(pad,y);ctx.lineTo(W-pad,y);ctx.stroke();}
    for(const r of atlasCatalog.records){const p=xy(r);ctx.fillStyle=r.group==='galaxy'?'#889cac':r.group==='cluster'?'#b9af82':'#669a80';ctx.beginPath();ctx.arc(p.x,p.y,1.3,0,Math.PI*2);ctx.fill();}
    if(preview){const p=xy(preview);ctx.strokeStyle='#50ed85';ctx.lineWidth=2;ctx.beginPath();ctx.arc(p.x,p.y,6,0,Math.PI*2);ctx.stroke();ctx.beginPath();ctx.moveTo(p.x-11,p.y);ctx.lineTo(p.x+11,p.y);ctx.moveTo(p.x,p.y-11);ctx.lineTo(p.x,p.y+11);ctx.stroke();}
   }
   function details(){
    const selected=preview&&targetSession.selected?.id===preview.id,pointed=selected&&targetSession.pointed?.id===preview.id,busy=targetSession.pending||bridge.sequence.active;
    $('#atlas-object-name').textContent=preview?preview.designation+' · '+preview.name:'Nenhum objeto encontrado';
    $('#atlas-object-info').textContent=preview?(AstroAtlas.TYPE_NAMES[preview.type]||'Objeto de céu profundo')+' · magnitude '+(preview.magnitude??'não informada')+(preview.size?' · '+preview.size+'′':''):'';
    $('#atlas-ra').textContent=preview?'AR '+AstroAtlas.formatRA(preview.ra):'';
    $('#atlas-dec').textContent=preview?'DEC '+AstroAtlas.formatDec(preview.dec):'';
    $('#atlas-use').disabled=!preview||busy;$('#atlas-use').textContent=selected?'Selecionado':'Selecionar';
    $('#atlas-goto').disabled=!selected||busy;$('#atlas-goto').textContent=targetSession.pending?'Simulando…':'GoTo simulado';
    $('#atlas-frame').disabled=!pointed||busy;
    $('#atlas-status').textContent=bridge.sequence.active?'Conclua ou cancele a captura para trocar/apontar o alvo.':targetSession.pending?'GoTo fictício em andamento. Nenhum comando ao equipamento.':pointed?'GoTo simulado concluído. Próximo: Enquadrar.':selected?'Alvo selecionado para a sessão. Próximo: GoTo simulado.':'Selecione um alvo para a sessão antes do GoTo.';
    drawMap();
   }
   function renderResults(){
    atlasQuery=input.value;atlasFilter=filter.value;
    const found=atlasCatalog.search(atlasQuery,atlasFilter);visible=found.records;
    if(!visible.some(r=>r.id===preview?.id))preview=visible[0]||null;
    atlasPreviewId=preview?.id||null;results.replaceChildren();
    $('#atlas-count').textContent=found.total+' encontrados'+(found.total>visible.length?' · '+visible.length+' exibidos':'');
    for(const r of visible){
     const item=document.createElement('button');item.type='button';item.setAttribute('role','listitem');item.dataset.targetId=r.id;item.classList.toggle('selected',r.id===preview?.id);
     const name=document.createElement('strong');name.textContent=r.designation+' · '+r.name;const info=document.createElement('small');info.textContent=AstroAtlas.TYPE_NAMES[r.type]||'Objeto de céu profundo';item.append(name,info);
     item.addEventListener('click',()=>{preview=r;atlasPreviewId=r.id;for(const b of results.querySelectorAll('button'))b.classList.toggle('selected',b.dataset.targetId===r.id);details();});results.append(item);
    }
    if(!visible.length){const empty=document.createElement('p');empty.textContent='Nenhum alvo corresponde à busca. Tente a designação M, NGC ou IC.';results.append(empty);}
    details();
   }
   atlasRefresh=details;
   input.addEventListener('input',renderResults);filter.addEventListener('change',renderResults);
   document.querySelectorAll('[data-atlas-query]').forEach(b=>b.addEventListener('click',()=>{input.value=b.dataset.atlasQuery;filter.value='';renderResults();}));
   $('#atlas-use').addEventListener('click',()=>{if(preview)selectSessionTarget(preview.id);});
   $('#atlas-goto').addEventListener('click',()=>{if(preview)simulateTargetGoto(preview.id);});
   $('#atlas-frame').addEventListener('click',()=>{if(targetSession.pointed?.id===preview?.id){openFraming();toast('Enquadramento ilustrativo do alvo da sessão. A foto local não possui calibração WCS.');}});
   canvas.addEventListener('click',event=>{
    const rect=canvas.getBoundingClientRect(),x=(event.clientX-rect.left)*canvas.width/rect.width,y=(event.clientY-rect.top)*canvas.height/rect.height;
    let best=null,distance=18*canvas.width/rect.width;
    for(const r of atlasCatalog.records){const px=22+(24-r.ra)/24*(canvas.width-44),py=10+(90-r.dec)/180*(canvas.height-30),d=Math.hypot(x-px,y-py);if(d<distance){best=r;distance=d;}}
    if(best){input.value=best.designation;filter.value='';preview=best;renderResults();}
   });
   renderResults();
  });
}
renderSessionTarget();

/* Rascunho em memória. Visualizar um painel move somente a vista do céu. */
'use strict';
const mosaicState={plan:null,visible:false,selected:null};
function mosaicStale(){const p=mosaicState.plan;return !!p&&(p.profileId!==activeProfile.id||p.focal!==state.focal||['width','height','sensorWidthMm','sensorHeightMm'].some(k=>p.camera[k]!==state.camera[k]));}
function mosaicVisibility(){
 const visible=planetariumState.active&&mosaicState.visible&&!!mosaicState.plan;
 $('#stage').classList.toggle('mosaic-visible',visible);$('#mosaic-strip').hidden=!visible;
 if(visible){$('#mosaic-summary').textContent=mosaicState.plan.rows+' × '+mosaicState.plan.columns+' · '+mosaicState.plan.panels.length+' painéis · SIM'+(mosaicStale()?' · perfil alterado':'');}
}
function drawMosaic(ctx,view){
 mosaicVisibility();if(!planetariumState.active||!mosaicState.visible||!mosaicState.plan)return;
 const stale=mosaicStale();ctx.save();
 for(const panel of mosaicState.plan.panels){
  const corners=panel.corners.map(p=>view.project(p.ra,p.dec));if(corners.some(p=>!p)||corners.some(p=>Math.abs(p.x)>view.width*20||Math.abs(p.y)>view.height*20))continue;
  const active=mosaicState.selected===panel.index;ctx.strokeStyle=stale?'#e6a250':active?'#f5c36d':'#53d586';ctx.fillStyle=active?'#00993320':'#00993309';ctx.lineWidth=active?2:1;ctx.setLineDash(stale?[5,4]:[]);ctx.beginPath();corners.forEach((p,i)=>i?ctx.lineTo(p.x,p.y):ctx.moveTo(p.x,p.y));ctx.closePath();ctx.fill();ctx.stroke();
  const center=view.project(panel.ra,panel.dec);if(center&&center.x>0&&center.x<view.width&&center.y>0&&center.y<view.height){ctx.fillStyle='#07110ddd';ctx.fillRect(center.x-12,center.y-10,24,20);ctx.font='12px Roboto,Arial';ctx.textAlign='center';ctx.fillStyle=active?'#f5c36d':'#b5f3ca';ctx.fillText(String(panel.index),center.x,center.y+4);}
 }
 ctx.restore();
}
function fitMosaic(){const p=mosaicState.plan;if(!p)return;planetariumState.view.setCenter(p.anchor.ra,p.anchor.dec);const ratio=Math.tan(p.extent.width*Math.PI/360)/Math.tan(p.extent.height*Math.PI/360);planetariumState.view.fitField(p.extent.width,ratio);if(typeof planetariumState.view.fitCoordinates==='function')planetariumState.view.fitCoordinates(p.panels.flatMap(p=>p.corners));requestSkyDraw();}
function previewMosaicPanel(index){
 const panel=mosaicState.plan?.panels.find(p=>p.index===index);if(!panel)return;
 mosaicState.selected=index;planetariumState.view.setCenter(panel.ra,panel.dec);requestSkyDraw();
 if($('#mosaic-status'))$('#mosaic-status').textContent='Vista do painel '+index+'. Nenhum GoTo ou captura executado.';
}
function renderMosaicList(){
 const list=$('#mosaic-list');if(!list)return;list.replaceChildren();const plan=mosaicState.plan;
 $('#mosaic-export').disabled=!plan;$('#mosaic-fit').disabled=!plan;$('#mosaic-show').disabled=!plan;
 if(!plan)return;
 $('#mosaic-count').textContent=plan.panels.length+' painéis · '+plan.field.width.toFixed(2)+'° × '+plan.field.height.toFixed(2)+'° por campo';
 for(const panel of plan.panels){const button=document.createElement('button');button.type='button';button.textContent='P'+String(panel.index).padStart(2,'0')+' · L'+panel.row+' C'+panel.column+' · '+AstroAtlas.formatRA(panel.ra)+' · '+AstroAtlas.formatDec(panel.dec);button.title='Pré-visualizar, sem mover equipamento. Rotação de catálogo '+panel.angle.toFixed(2)+'°';button.addEventListener('click',()=>previewMosaicPanel(panel.index));list.append(button);}
 $('#mosaic-status').textContent=mosaicStale()?'Perfil/focal mudou. Gere novamente para usar os dados atuais.':'Rascunho em memória. Sobreposição nominal no plano central; validar futuramente por astrometria.';
}
function exportMosaic(){
 if(!mosaicState.plan)return;const blob=new Blob([JSON.stringify(mosaicState.plan,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='astroberry-mosaico-rascunho.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function openMosaic(){
 if(typeof planningState!=='undefined'&&planningState.mode)finishPlanning(false);
 if(typeof stopSkySensors==='function')stopSkySensors('Pausado para planejar o mosaico.');
 if(!planetariumState.active)showPlanetarium();closeFraming();$('#sky-object').hidden=true;
 const old=mosaicState.plan;let anchor=old?{...old.anchor,targetId:old.targetId}:{ra:planetariumState.view.ra,dec:planetariumState.view.dec,label:'Centro da vista',targetId:null};
 utility('Mosaico · PLANEJAMENTO SIMULADO','<p class="hint">Defina a grade e gere o rascunho. Não executa apontamento, rotação ou captura.</p><form id="mosaic-form"><div class="mosaic-fields"><label>Linhas<input id="mosaic-rows" type="number" min="1" max="5" step="1" value="2" required></label><label>Colunas<input id="mosaic-columns" type="number" min="1" max="5" step="1" value="2" required></label><label>Sobreposição · %<input id="mosaic-overlap" type="number" min="0" max="50" step="1" value="20" required></label><label>Rotação · °<input id="mosaic-angle" type="number" min="0" max="359.9" step="0.1" value="0" required></label></div><label>Ordem<select id="mosaic-order"><option value="snake">Serpentina</option><option value="rows">Por linhas</option></select></label><p id="mosaic-optics" class="hint"></p><div class="mosaic-buttons"><button id="mosaic-use-view" type="button">Centro da vista</button><button id="mosaic-use-target" type="button">Alvo da sessão</button></div><p id="mosaic-anchor" class="hint"></p><button id="mosaic-generate" class="green" type="submit">Gerar / atualizar grade</button></form><p id="mosaic-count" class="hint"></p><div class="mosaic-buttons"><button id="mosaic-fit" type="button">Ajustar vista</button><button id="mosaic-show" type="button">Ver grade</button><button id="mosaic-export" type="button">Exportar JSON</button></div><label>Painel para GoTo planejado<input id="mosaic-goto-index" type="number" min="1" max="25" step="1" value="1"></label><button id="mosaic-goto-panel" type="button">GoTo painel real</button><div id="mosaic-list" aria-label="Painéis planejados"></div><p id="mosaic-status" role="status"></p><p class="hint">Plano não é sequência executável. Recarregar a página descarta o rascunho; exporte para guardar.</p>',()=>{
  $('#utility-panel').classList.add('mosaic-panel');
  const label=()=>{$('#mosaic-anchor').textContent=anchor.label+' · AR '+AstroAtlas.formatRA(anchor.ra)+' · DEC '+AstroAtlas.formatDec(anchor.dec);};label();
  $('#mosaic-optics').textContent='Perfil: '+activeProfile.name+' · focal '+state.focal+' mm · sensor '+state.camera.sensorWidthMm+' × '+state.camera.sensorHeightMm+' mm';
  if(old)for(const k of ['rows','columns','overlap','angle','order'])$('#mosaic-'+k).value=old[k];else $('#mosaic-angle').value=rotation.desiredAngle;
  $('#mosaic-use-target').disabled=!targetSession.selected;
  $('#mosaic-use-view').addEventListener('click',()=>{anchor={ra:planetariumState.view.ra,dec:planetariumState.view.dec,label:'Centro da vista',targetId:null};label();});
  $('#mosaic-use-target').addEventListener('click',()=>{const t=targetSession.selected;if(t){anchor={ra:t.ra,dec:t.dec,label:t.designation+' · '+t.name,targetId:t.id};label();}});
  $('#mosaic-form').addEventListener('submit',e=>{e.preventDefault();if(!e.target.reportValidity())return;
   try{const input={...anchor,profileId:activeProfile.id,profileName:activeProfile.name,camera:state.camera,focal:state.focal,order:$('#mosaic-order').value};for(const k of ['rows','columns','overlap','angle'])input[k]=Number($('#mosaic-'+k).value);const plan=AstroMosaic.createPlan(input);mosaicState.plan=plan;mosaicState.visible=true;mosaicState.selected=null;renderMosaicList();fitMosaic();}
   catch(error){$('#mosaic-status').textContent=error.message;}
  });
  $('#mosaic-goto-panel').addEventListener('click',()=>{const el=$('#mosaic-goto-index'),index=Number(el.value);if(!el.reportValidity()||!Number.isInteger(index)||!mosaicState.plan?.panels.some(p=>p.index===index)){toast('Escolha um painel existente.');return;}gotoPlannedMosaic(index);});
  $('#mosaic-fit').addEventListener('click',fitMosaic);$('#mosaic-show').addEventListener('click',()=>{mosaicState.visible=true;$('#utility-panel').hidden=true;fitMosaic();});$('#mosaic-export').addEventListener('click',exportMosaic);renderMosaicList();
 });
}
$('#mosaic-button').addEventListener('click',openMosaic);$('#mosaic-edit').addEventListener('click',openMosaic);
$('#mosaic-hide').addEventListener('click',()=>{mosaicState.visible=false;mosaicVisibility();requestSkyDraw();});

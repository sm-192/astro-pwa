/* Stellarium é carregado somente ao abrir o planetário. Fallback identificado. */
'use strict';
const stellariumState={renderer:new AstroStellarium.Renderer($('#stellarium-canvas')),active:false,lastFrame:0,failed:false};
function stellariumCatalogRecord(record){if(!record)return null;for(const name of [record.designation,...record.aliases]){const known=atlasCatalog.resolve(name);if(known){record={...record,name:known.name,designation:known.designation};break;}}return atlasCatalog.addTransient(record);}
function pickStellariumObject(point){if(!stellariumState.active)return false;const record=stellariumCatalogRecord(stellariumState.renderer.pick(point.x,point.y));if(record)previewSkyObject(record,true);else{planetariumState.preview=null;$('#sky-object').hidden=true;requestSkyDraw();}return true;}
function searchStellariumObject(query){if(!stellariumState.active)return null;return stellariumCatalogRecord(stellariumState.renderer.find(query));}
function stellariumFallback(error){
 stellariumState.failed=true;stellariumState.active=false;stellariumState.renderer.status='failed';
 const old=planetariumState.view;planetariumState.view=new AstroPlanetarium.SkyView({ra:old.ra,dec:old.dec,fov:old.fov,width:old.width,height:old.height});
 $('#stellarium-canvas').hidden=true;$('#stage').classList.remove('stellarium-ready');$('#image-source').textContent='Planetário de contingência · Stellarium indisponível';
 toast('Stellarium indisponível: '+error.message+' Usando visualização anterior.');requestSkyDraw();
}
$('#stellarium-canvas').addEventListener('webglcontextlost',event=>{event.preventDefault();stellariumFallback(Error('Contexto gráfico perdido. Recarregue para tentar novamente.'));});
function startStellarium(){
 if(location.protocol==='file:'||new URLSearchParams(location.search).get('renderer')==='legacy')return;
 if(stellariumState.failed||stellariumState.active)return;
 const renderer=stellariumState.renderer;
 renderer.ensure().then(()=>{
  if(stellariumState.active)return;
  const old=planetariumState.view;planetariumState.view=new AstroStellarium.View({ra:old.ra,dec:old.dec,fov:old.fov,width:old.width,height:old.height},renderer);
  stellariumState.active=true;$('#stage').classList.add('stellarium-ready');$('#stellarium-canvas').hidden=!planetariumState.active;
  if(planetariumState.active)$('#image-source').textContent='Stellarium · catálogos locais';requestSkyDraw();
 }).catch(stellariumFallback);
}
function drawStellariumOverlay(ctx,view){
 const preview=planetariumState.preview;if(preview){const p=view.project(preview.ra,preview.dec);if(p){ctx.strokeStyle='#55ee8a';ctx.lineWidth=1.4;ctx.beginPath();ctx.arc(p.x,p.y,10,0,Math.PI*2);ctx.moveTo(p.x-16,p.y);ctx.lineTo(p.x+16,p.y);ctx.moveTo(p.x,p.y-16);ctx.lineTo(p.x,p.y+16);ctx.stroke();}}
 planetariumState.hitObjects=[];if(typeof drawMosaic==='function')drawMosaic(ctx,view);
 $('#sky-readout').textContent='STELLARIUM LOCAL · '+view.fov.toFixed(1)+'° · AR '+AstroAtlas.formatRA(view.ra)+' · DEC '+AstroAtlas.formatDec(view.dec)+' · vista equatorial';
 $('#image-source').textContent='Stellarium · catálogos locais';positionImage();
}

/* Stellarium é carregado somente ao abrir o planetário. Fallback identificado. */
'use strict';
const stellariumState={renderer:new AstroStellarium.Renderer($('#stellarium-canvas')),active:false,lastFrame:0,failed:false};
function stellariumCatalogRecord(record){if(!record)return null;for(const name of [record.designation,...record.aliases]){const known=atlasCatalog.resolve(name);if(known){record={...record,name:known.name,designation:known.designation};break;}}return atlasCatalog.addTransient(record);}
function pickStellariumObject(point,alreadyPicked=false){if(!stellariumState.active)return false;const record=stellariumCatalogRecord(alreadyPicked?stellariumState.renderer.objectRecord(stellariumState.renderer.module.core.selection):stellariumState.renderer.pick(point.x,point.y));if(record)previewSkyObject(record,true);else{planetariumState.preview=null;$('#sky-object').hidden=true;requestSkyDraw();}return true;}
function searchStellariumObject(query){if(!stellariumState.active)return null;return stellariumCatalogRecord(stellariumState.renderer.find(query));}
function stellariumFallback(error){
 if(typeof planningState!=='undefined'&&planningState.mode)finishPlanning(false);
 if(typeof stopSkySensors==='function')stopSkySensors('Stellarium indisponível.');stellariumState.failed=true;stellariumState.active=false;stellariumState.renderer.status='failed';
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
  if(typeof skyObserver!=='undefined')renderer.applyObserver(skyObserver.snapshot());const old=planetariumState.view;planetariumState.view=new AstroStellarium.View({ra:old.ra,dec:old.dec,fov:old.fov,width:old.width,height:old.height},renderer);
  stellariumState.active=true;$('#stage').classList.add('stellarium-ready');$('#stellarium-canvas').hidden=!planetariumState.active;
  if(planetariumState.active)$('#image-source').textContent='Stellarium · catálogos locais';requestSkyDraw();
 }).catch(stellariumFallback);
}
function drawStellariumOverlay(ctx,view){
 planetariumState.hitObjects=[];if(typeof drawMosaic==='function')drawMosaic(ctx,view);
 const observer=typeof skyObserver!=='undefined'?skyObserver.snapshot():null;
 $('#sky-readout').textContent='STELLARIUM LOCAL · '+view.fov.toFixed(1)+'° · AR '+AstroAtlas.formatRA(view.ra)+' · DEC '+AstroAtlas.formatDec(view.dec)+' · projeção nativa · '+(observer?.positionValid?observer.source:'GPSd pendente');
 $('#image-source').textContent='Stellarium · catálogos locais';positionImage();
}

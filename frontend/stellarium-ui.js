/* Stellarium é carregado somente ao abrir o planetário. Fallback identificado. */
'use strict';
const stellariumState={renderer:new AstroStellarium.Renderer($('#stellarium-canvas')),active:false,lastFrame:0,failed:false};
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
 const hits=[],W=view.width,H=view.height;
 // Somente regiões visíveis precisam da conversão de coordenadas do motor.
 const project=v=>{const p=AstroPlanetarium.SkyView.prototype.projectVector.call(view,v);if(!p||p.x< -W*.1||p.x>W*1.1||p.y< -H*.1||p.y>H*1.1)return null;return view.projectVector(v);};
 for(const star of skyStars){const record=atlasCatalog.get('HIP '+star.id);if(!record)continue;const p=project(star.v);if(p)hits.push({record,x:p.x,y:p.y});}
 const limit=Math.min(14,7+Math.max(0,Math.log2(75/view.fov))*2);
 for(const item of skyObjects){const r=item.record;if((r.magnitude===null||r.magnitude>limit)&&r.id!==planetariumState.preview?.id)continue;const p=project(item.v);if(p)hits.push({record:r,x:p.x,y:p.y});}
 const preview=planetariumState.preview;if(preview){const p=view.project(preview.ra,preview.dec);if(p){ctx.strokeStyle='#55ee8a';ctx.lineWidth=1.4;ctx.beginPath();ctx.arc(p.x,p.y,10,0,Math.PI*2);ctx.moveTo(p.x-16,p.y);ctx.lineTo(p.x+16,p.y);ctx.moveTo(p.x,p.y-16);ctx.lineTo(p.x,p.y+16);ctx.stroke();}}
 planetariumState.hitObjects=hits;if(typeof drawMosaic==='function')drawMosaic(ctx,view);
 $('#sky-readout').textContent='STELLARIUM LOCAL · '+view.fov.toFixed(1)+'° · AR '+AstroAtlas.formatRA(view.ra)+' · DEC '+AstroAtlas.formatDec(view.dec)+' · vista equatorial';
 $('#image-source').textContent='Stellarium · catálogos locais';positionImage();
}

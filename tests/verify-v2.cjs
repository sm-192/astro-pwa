'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const F = require('../frontend/framing.js');
async function main() {
  assert.equal(F.normalize(-90), 270);
  assert.equal(F.normalize(720), 0);
  assert.equal(new F.RotationModel(359.99).desiredAngle, 90);
  assert.equal(new F.RotationModel(-359.99).desiredAngle, -90);
  assert.throws(() => F.fieldOfView(0), RangeError);
  assert.throws(() => F.fieldOfView('abc'), RangeError);
  assert.throws(() => F.fieldOfView(4001), RangeError);
  assert(F.fieldOfView(100).width < F.fieldOfView(50).width);
  const fov = F.fieldOfView(50);
  assert(Math.abs(fov.width - 25.142) < .01);
  assert(Math.abs(fov.height - 16.949) < .01);
  for (const [w,h] of [[900,368],[720,318],[1200,450],[400,700],[280,220]]) {
    const image = F.containedRect(w,h,1920,1080);
    assert(Math.abs(image.width/image.height - 16/9) < 1e-9);
    assert(image.width <= w + 1e-9 && image.height <= h + 1e-9);
    for (const focal of [8,50,200,4000]) {
      const rect = F.overlaySize(image.width,image.height,focal);
      assert(Math.abs(rect.width/rect.height - 1.5) < 1e-9);
      assert(Math.hypot(rect.width,rect.height) <= Math.min(image.width,image.height) + 1e-9);
    }
  }
  assert.equal(F.gestureAngle(0,0,Math.PI/2),90);
  assert.equal(F.gestureAngle(80,0,Math.PI/6),90);
  assert.equal(F.gestureAngle(0,0,-Math.PI/2),-90);
  assert.equal(F.gestureAngle(0,Math.PI,-Math.PI/2),90);
  const model = new F.RotationModel(12.3);
  let calls=0;
  const adapter={simulated:true,rotateTo:async angle=>{calls++;return {simulated:true,angle};}};
  model.setDesired(F.gestureAngle(model.desiredAngle,0,Math.PI/2));
  assert.equal(model.desiredAngle,90);
  assert.equal(model.reportedAngle,12.3);
  assert.equal(calls,0,'gesto nao pode invocar o adaptador');
  model.cancel();assert.equal(model.desiredAngle,12.3);assert.equal(calls,0);
  model.setDesired(42.7);await model.confirm(adapter);
  assert.equal(calls,1);assert.equal(model.reportedAngle,42.7);
  model.setDesired(100);model.cancel();assert.equal(model.desiredAngle,42.7);
  await assert.rejects(model.confirm({simulated:false,rotateTo(){throw Error('never');}}));
  assert.equal(model.reportedAngle,42.7);
  let finish;
  const pending=model.confirm({simulated:true,rotateTo:()=>new Promise(resolve=>finish=resolve)});
  assert.equal(model.pending,true);assert.throws(()=>model.setDesired(70));
  assert.equal(model.cancel(),false);
  await assert.rejects(model.confirm(adapter));
  finish({simulated:true,angle:42.7});await pending;assert.equal(model.pending,false);
  model.setDesired(70);
  await assert.rejects(model.confirm({simulated:true,rotateTo:async()=>{throw Error('falha simulada');}}));
  assert.equal(model.pending,false);assert.equal(model.reportedAngle,42.7);
  await assert.rejects(model.confirm({simulated:true,rotateTo:async()=>({simulated:true,angle:270})}));
  assert.equal(model.reportedAngle,42.7);assert.equal(model.pending,false);
  model.setDesired(-45.2);assert.equal(model.reportedAngle,42.7);await model.confirm(adapter);
  assert.equal(model.reportedAngle,-45.2);model.setDesired(-1000);assert.equal(model.desiredAngle,-90);
  model.cancel();assert.equal(model.desiredAngle,-45.2);
  await assert.rejects(model.confirm({simulated:true,rotateTo:async()=>({simulated:true,angle:NaN})}));
  assert.equal(model.pending,false);assert.equal(model.reportedAngle,-45.2);
  const source=fs.readFileSync(__dirname+'/../frontend/app.js','utf8');
  assert(!/fetch\s*\(|new\s+WebSocket|serviceWorker\.register/.test(source));
  assert(!/https?:\/\/|['"]\/api|['"]\/ws/.test(source));
  const swSource=fs.readFileSync(__dirname+'/../frontend/sw.js','utf8');
  assert(!/caches\.(delete|keys)|clients\.claim|skipWaiting\(/.test(swSource));
  for(const scope of ['http://test/pwa/','http://test/','http://test/pwa-other/']) {
    const events={},opened=[],network=[],responded=[];
    const cache={addAll:async assets=>{assert(assets.every(x=>x.startsWith('/pwa/')));},match:async()=>null};
    const context={URL,self:{registration:{scope},location:{origin:'http://test'},addEventListener:(name,fn)=>events[name]=fn},caches:{open:async name=>{assert.equal(name,'astroberry-pwa-visual-v2');opened.push(name);return cache;}},fetch:async req=>{network.push(req.url);return {ok:true};}};
    vm.runInNewContext(swSource,context);
    let installed;events.install({waitUntil:p=>installed=p});if(installed)await installed;
    const validScope=scope==='http://test/pwa/';assert.equal(opened.length,validScope?1:0);
    for(const [url,method] of [['http://test/api/status','GET'],['http://test/ws','GET'],['http://other/pwa/app.js','GET'],['http://test/pwa/app.js','POST'],['http://test/pwa-other/app.js','GET'],['http://test/pwa/app.js?t=1','GET']]) {
      events.fetch({request:{url,method},respondWith:()=>assert.fail('requisicao fora do escopo interceptada')});
    }
    events.fetch({request:{url:'http://test/pwa/app.js',method:'GET'},respondWith:p=>responded.push(p)});
    await Promise.all(responded);assert.equal(responded.length,validScope?1:0);
    assert.equal(network.length,validScope?1:0);
  }
  console.log('PASS: geometria 3:2, FOV, layouts paisagem/retrato, limites de focal e angulo');
  console.log('PASS: gesto altera somente desejado; confirmar, cancelar, concorrencia e falhas isoladas');
  console.log('PASS: app sem rede; SW /pwa/ e cache proprio, ignorando rotas globais e origens externas');
}
main().catch(error=>{console.error(error);process.exitCode=1;});

'use strict';
const assert=require('node:assert/strict'),M=require('../frontend/mosaic.js'),S=require('../frontend/planetarium.js'),F=require('../frontend/framing.js');
const options={ra:5.5,dec:-5,rows:2,columns:3,overlap:20,angle:0,focal:200,camera:{...F.CAMERA},order:'snake',profileId:'test',profileName:'Teste'};
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),norm=v=>v.map(x=>x/Math.hypot(...v)),add=(a,b)=>a.map((x,i)=>x+b[i]),distance=(a,b)=>Math.acos(Math.min(1,Math.max(-1,dot(S.vector(a.ra,a.dec),S.vector(b.ra,b.dec)))))*180/Math.PI;
const plan=M.createPlan(options);assert.equal(plan.panels.length,6);assert.deepEqual(plan.panels.map(p=>p.column),[1,2,3,3,2,1]);assert.deepEqual(plan.panels.map(p=>p.index),[1,2,3,4,5,6]);assert(plan.simulated&&plan.status==='draft');
assert.deepEqual(M.createPlan({...options,order:'rows'}).panels.map(p=>p.column),[1,2,3,1,2,3]);
for(const [ra,dec] of [[23.999,89],[.001,-89],[12,0],[5.5,-5]])for(const angle of [0,45,137,359.9]){
 const p=M.createPlan({...options,ra,dec,angle});
 const mean=S.coordinates(norm(p.panels.reduce((a,x)=>add(a,S.vector(x.ra,x.dec)),[0,0,0])));assert(distance(mean,{ra,dec})<1e-5,'Centro esferico mudou');
 for(const cell of p.panels){assert(cell.ra>=0&&cell.ra<24&&Math.abs(cell.dec)<=90);assert.equal(cell.corners.length,4);assert(Number.isFinite(cell.angle));
  const v=cell.corners.map(c=>S.vector(c.ra,c.dec)),l=norm(add(v[0],v[3])),r=norm(add(v[1],v[2]));const width=Math.acos(Math.min(1,dot(l,r)))*180/Math.PI;assert(Math.abs(width-p.field.width)<1e-7,'FOV por painel errado');
 }
}
const one=M.createPlan({...options,rows:1,columns:1});assert(distance(one.panels[0],one.anchor)<1e-5);
const dense=M.createPlan({...options,overlap:50});assert(distance(dense.panels[0],dense.panels[1])<distance(plan.panels[0],plan.panels[1]));
assert(M.createPlan({...options,focal:400}).field.width<plan.field.width);assert(M.createPlan({...options,camera:{...F.CAMERA,sensorWidthMm:30}}).field.width>plan.field.width);
assert.throws(()=>{plan.panels[0].ra=4;},TypeError);assert(!Object.isFrozen(options.camera));
for(const change of [{rows:0},{columns:6},{rows:1.5},{overlap:-1},{overlap:51},{angle:360},{focal:0},{ra:24},{dec:91},{rows:NaN},{order:'bad'},{focal:8,rows:5,columns:5}])assert.throws(()=>M.createPlan({...options,...change}));
const roundtrip=JSON.parse(JSON.stringify(plan));assert.equal(roundtrip.format,'astroberry-mosaic-plan');assert.equal(roundtrip.panels.length,6);
console.log('PASS: mosaico esferico, AR/polos, 1x1/2x3, serpentina, FOV real por painel, sobreposicao, focal/sensor, plano imutavel e validacao');

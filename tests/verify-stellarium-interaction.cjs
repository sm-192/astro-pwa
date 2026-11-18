'use strict';
const assert=require('node:assert/strict');require('../frontend/planetarium.js');require('../frontend/stellarium-renderer.js');
const {renderScale}=global.AstroStellarium;
assert.equal(renderScale(900,368,2.75,4096),2.75);assert.equal(renderScale(900,368,3,4096),3);assert(renderScale(4000,2000,3,4096)<=Math.sqrt(8388608/8000000));assert(renderScale(900,368,3,1024)<=1024/900);assert.equal(renderScale(0,0,3),1);
const A=require('../frontend/atlas.js');const cat=new A.Catalog({metadata:{},objects:[]});
const record={id:'STEL:star1',designation:'HIP 999',name:'Estrela',aliases:['HIP 999'],ra:3,dec:-2,type:'star',magnitude:5,size:''};cat.addTransient(record);assert.equal(cat.get(record.id).name,'Estrela');assert.equal(cat.resolve('HIP 999').id,record.id);assert.equal(cat.records.length,0);assert(Object.isFrozen(cat.get(record.id)));
const session=new A.TargetSession(cat);session.select(record.id);cat.addTransient({...record,ra:3.01});session.select(record.id);assert.equal(session.selected.ra,3.01);assert.equal(session.pointed,null);assert.throws(()=>cat.addTransient({...record,ra:25}));assert.equal(cat.get(record.id).ra,3.01);
console.log('PASS: resolucao nativa 2.75x/3x com limites GPU, catalogo transitorio validado, busca e atualizacao explicita de coordenadas');

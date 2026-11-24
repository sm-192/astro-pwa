'use strict';
const assert=require('node:assert/strict'),P=require('../frontend/profiles.js');
const original=JSON.parse(JSON.stringify(P.DEFAULT)),before=JSON.stringify(original);
const e={name:'CCD Simulator',propertiesKnown:true,values:{sensorWidthPx:4752,sensorHeightPx:3168,pixelWidthUm:4.7,pixelHeightUm:4.7}};
const draft=P.fromObservedCamera(original,e);
assert.equal(draft.id,'');assert.equal(draft.camera.model,'CCD Simulator');
assert.equal(draft.camera.width,4752);assert(Math.abs(draft.camera.sensorWidthMm-22.3344)<1e-9);
assert.equal(draft.focalLength,original.focalLength);assert.deepEqual(draft.mountConnection,original.mountConnection);
assert.equal(JSON.stringify(original),before);
for(const field of ['sensorWidthPx','sensorHeightPx','pixelWidthUm','pixelHeightUm']){
 for(const bad of [null,0,NaN,Infinity,'4752'])assert.throws(()=>P.fromObservedCamera(original,{...e,values:{...e.values,[field]:bad}}));
}
assert.throws(()=>P.fromObservedCamera(original,{...e,propertiesKnown:false}));
assert.throws(()=>P.fromObservedCamera(original,{...e,values:{...e.values,sensorWidthPx:4752.5}}));
assert.throws(()=>P.fromObservedCamera(original,{...e,values:{...e.values,pixelWidthUm:99999}}));
console.log('PASS: observed sensor -> review draft, correct units, original unchanged, incomplete/invalid metadata rejected');

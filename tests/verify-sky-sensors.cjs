'use strict';const assert=require('node:assert/strict'),P=require('../frontend/sky-sensors.js');
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),near=(a,b)=>assert(Math.hypot(...a.map((x,i)=>x-b[i]))<1e-8);
for(const angle of [0,90,180,270])for(const [a,b,g] of [[0,90,0],[359,0,-90],[1,-170,80],[180,45,-45]]){const p=P.devicePose(a,b,g,angle);assert(Math.abs(dot(p.direction,p.up))<1e-8);assert(Math.abs(Math.hypot(...p.direction)-1)<1e-8);assert(Math.abs(Math.hypot(...p.right)-1)<1e-8);}
assert.equal(P.devicePose(null,0,0),null);assert.equal(P.devicePose(NaN,0,0),null);
const track=new P.RelativeTracker(),base=P.devicePose(0,90,0,90),view={direction:[0,0,-1],up:[0,1,0],right:[1,0,0]};near(track.sample(base,view).direction,view.direction);near(track.sample(base,view).up,view.up);const moved=track.sample(P.devicePose(30,90,0,90),view);assert(Math.hypot(...moved.direction.map((x,i)=>x-view.direction[i]))>.1);
track.reset();near(track.sample(P.devicePose(359,90,0,90),view).direction,view.direction);const wrap=track.sample(P.devicePose(1,90,0,90),view);assert(Math.hypot(...wrap.direction.map((x,i)=>x-view.direction[i]))<.04,'Salto em 360 graus');
let time=100000;const observer=new P.ObserverContext(()=>time),seen=[];const off=observer.subscribe(x=>seen.push(x));assert.equal(observer.snapshot().positionValid,false);assert.equal(observer.snapshot().latitude,null);
observer.update({latitude:-23,longitude:-46,elevation:800,utc:200000,source:'simulation'});time+=500;assert.equal(observer.snapshot().utc,200500);assert(observer.snapshot().positionValid);assert.throws(()=>observer.update({latitude:91,longitude:0,elevation:0,utc:1,source:'gpsd'}));assert.equal(observer.snapshot().latitude,-23);observer.clear();assert.equal(observer.snapshot().positionValid,false);off();assert.equal(seen.length,3);
console.log('PASS: pose W3C em paisagem, bases ortogonais, giro relativo/360, recalibracao, contexto futuro gpsd, tempo e invalidacao sem hardware');
const real=new P.ObserverContext(()=>time);
real.update({latitude:-10,longitude:30,elevation:null,utc:300000,source:'gpsd',timeSource:'pi-clock'});
assert.equal(real.snapshot().elevation,null);assert(real.snapshot().positionValid);
time+=15001;assert.equal(real.snapshot().positionValid,false);
assert.throws(()=>real.update({latitude:0,longitude:0,elevation:null,utc:1,source:'manual'}));

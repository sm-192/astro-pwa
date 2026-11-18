'use strict';
const assert=require('node:assert/strict'),P=require('../frontend/battery.js');
const pack=new P.MockBattery(),events=[],off=pack.subscribe(s=>events.push(s));
assert.equal(P.presentation(pack.snapshot()).label,'—%');assert.equal(events.length,1);
for(const n of [0,5,10,20,50,75,100]){pack.setDemo(n);const p=P.presentation(pack.snapshot());assert.equal(p.percent,n);assert.equal(p.width,26*n/100);assert.equal(p.low,n<=20);assert.equal(p.critical,n<=10);assert(p.simulated);}
pack.setDemo(50,true);assert(P.presentation(pack.snapshot()).charging);pack.setDemo(null,true);assert.equal(pack.snapshot().percent,null);assert.equal(pack.snapshot().charging,false);
for(const n of [-1,101,NaN,Infinity,'50',undefined])assert.throws(()=>pack.setDemo(n),RangeError);
const copy=pack.snapshot();copy.percent=99;assert.equal(pack.snapshot().percent,null);off();const count=events.length;pack.setDemo(30);assert.equal(events.length,count);
console.log('PASS: bateria desconhecida, 0-100%, cores, carga baixa/critica, carregamento, assinatura e validacao sem sensor');

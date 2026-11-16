'use strict';
const assert=require('node:assert/strict');
const {MockCaptureSequence,settings}=require('../frontend/capture-sequence.js');
let now=0;
const s=new MockCaptureSequence({clock:()=>now,wallClock:()=>100000+now});
const config={exposure:2,quantity:3,iso:800,profile:'Meu perfil',camera:'Exemplo'};
assert.equal(s.status,'idle');s.start(config);
assert.throws(()=>s.start(config));
now=1500;assert.equal(s.tick().completed,0);assert.equal(s.snapshot().frameElapsed,1.5);
const paused=s.pause();assert.equal(paused.status,'paused');
now=100000;assert.deepEqual(s.tick(),paused,'tempo pausado nao pode gerar quadros');
s.resume();now+=500;assert.equal(s.tick().completed,1);assert.equal(s.history().length,1);
now+=4000;assert.equal(s.tick().status,'completed');assert.equal(s.snapshot().completed,3);assert.equal(s.snapshot().percent,100);
assert.equal(s.history().length,3);s.tick();s.resume();s.pause();assert.equal(s.history().length,3,'nao duplicar quadros ao concluir');
assert(s.history().every(r=>r.simulated&&!('filepath' in r)&&!('filename' in r)));
const record=s.history()[0];record.iso=999;assert.equal(s.history()[0].iso,800);
// Nova rodada conserva o historico anterior; cancelar descarta apenas o quadro parcial.
s.start(config);now+=2500;s.tick();assert.equal(s.history().length,4);
assert.equal(s.cancel().status,'cancelled');assert.equal(s.snapshot().completed,1);assert.equal(s.snapshot().frameElapsed,0);
now+=100000;s.tick();assert.equal(s.history().length,4);
// Regras atomicas: configuracao invalida nao apaga andamento/historico.
const before=s.snapshot();
for(const value of [{...config,quantity:0},{...config,quantity:1.2},{...config,quantity:1000},{...config,exposure:NaN},{...config,exposure:0},{...config,exposure:4000}])assert.throws(()=>s.start(value));
assert.deepEqual(s.snapshot(),before);
assert.throws(()=>settings({...config,iso:1}));
// Uma aba atrasada recupera o tempo simulado em um unico tick, com historico limitado.
s.start({...config,exposure:.001,quantity:999});now+=2000;
assert.equal(s.tick().completed,999);assert.equal(s.history().length,200);
assert.equal(new Set(s.history().map(r=>r.id)).size,200);
assert.equal(s.history().at(-1).index,999);
// Pausar exatamente no fim nao transforma uma rodada concluida em pausada.
s.start({...config,quantity:1});now+=2000;assert.equal(s.pause().status,'completed');
// Cancelar uma pausa conserva quadros; retomar antes de pausar e cancelar idle sao inofensivos.
const other=new MockCaptureSequence({clock:()=>now});assert.equal(other.cancel().status,'idle');assert.equal(other.resume().status,'idle');
other.start(config);now+=1000;other.pause();assert.equal(other.cancel().status,'cancelled');
const cancelled=other.snapshot();now+=10000;assert.deepEqual(other.tick(),cancelled);
console.log('PASS: iniciar, pausar/retomar sem perder exposicao parcial, concluir, cancelar e reiniciar');
console.log('PASS: sem duplicacao, atraso de timers, validacao atomica e historico limitado sem arquivos reais');

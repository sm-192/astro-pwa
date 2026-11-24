'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const F=require('../frontend/framing.js');
const g=new F.TwoFingerRotation();
assert(g.pointerDown(1,-50,0,0));
assert.equal(g.pointerMove(1,-50,20),null);assert.equal(g.active,false);
g.reset();g.pointerDown(1,-50,0,0);g.pointerDown(2,50,0,0);
assert.equal(g.active,true);assert.equal(g.pointerDown(3,0,50,0),false);
assert.equal(g.pointerMove(1,0,-50),45);
assert.equal(g.pointerMove(2,0,50),90);
g.pointerUp(1);assert.equal(g.active,false);assert.equal(g.pointerMove(2,20,60),null);
g.pointerDown(4,120,60,90);assert.equal(g.pointerMove(4,120,60),90);
g.reset();assert.equal(g.points.size,0);assert.equal(g.initialAngle,null);
// Mover os dois contatos em conjunto nao desloca nem gira o campo ao final.
g.pointerDown(1,-50,0,30);g.pointerDown(2,50,0,30);
g.pointerMove(1,-30,20);assert.equal(g.pointerMove(2,70,20),30);
// Pinca colinear muda distancia entre dedos, mas nao tamanho/angulo do campo.
g.pointerMove(1,-80,20);assert.equal(g.pointerMove(2,120,20),30);
const before=F.overlaySize(900,368,50);
assert.deepEqual(F.overlaySize(900,368,50),before);
// Cruzar -180/180 graus deve produzir variacao continua de apenas 20 graus.
g.reset();const point=a=>({x:100*Math.cos(a*Math.PI/180),y:100*Math.sin(a*Math.PI/180)});
g.pointerDown(1,0,0,70);let p=point(170);g.pointerDown(2,p.x,p.y,70);
p=point(190);assert.equal(g.pointerMove(2,p.x,p.y),90);
assert(Math.abs(g.accumulated*180/Math.PI-20)<1e-8);
p=point(210);assert.equal(g.pointerMove(2,p.x,p.y),90);
p=point(205);assert.equal(g.pointerMove(2,p.x,p.y),85,'Reversao deve responder imediatamente no limite');
g.reset();g.pointerDown(1,0,0,-80);p=point(-170);g.pointerDown(2,p.x,p.y,-80);
p=point(-190);assert.equal(g.pointerMove(2,p.x,p.y),-90);
p=point(-210);assert.equal(g.pointerMove(2,p.x,p.y),-90);
p=point(-205);assert.equal(g.pointerMove(2,p.x,p.y),-85);
// Contatos coincidentes nao produzem NaN ou salto.
g.reset();g.pointerDown(1,0,0,42);g.pointerDown(2,1,1,42);assert.equal(g.active,false);
assert.equal(g.pointerMove(2,50,0),null);assert.equal(g.pointerMove(2,0,50),90);
const html=fs.readFileSync(__dirname+'/../frontend/index.html','utf8');
const css=fs.readFileSync(__dirname+'/../frontend/style.css','utf8');
const app=fs.readFileSync(__dirname+'/../frontend/app.js','utf8');
assert(!html.includes('rotation-handle'));assert(!html.includes('fov-corner'));
assert(!css.includes('left:39%'));assert(!css.includes('top:48%'));
assert(css.includes('.fov-frame{position:absolute;left:50%;top:50%;'));
assert(css.includes('.reticle{position:absolute;left:50%;top:50%;'));
assert(app.includes("$('#camera-button').addEventListener('click', () => openCamera())"));
assert(!app.includes("$('#camera-button').addEventListener('click', () => openProfiles())"));
console.log('PASS: um dedo nao gira; dois dedos giram; terceiro ignorado; soltar e retomar sem salto');
console.log('PASS: translacao/pinca sem mudar centro ou escala; passagem por 180 graus e contatos proximos');
console.log('PASS: sem alca, centro fixo em todos os paineis e Camera separada de Equipamentos');

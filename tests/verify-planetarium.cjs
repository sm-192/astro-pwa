const assert=require('node:assert/strict');
const {SkyView}=require('../frontend/planetarium.js'),d3=require('../frontend/vendor/d3.v3.min.js');
for(const [ra,dec] of [[5.5,-5],[23.99,40],[.01,-75],[12,89]]){
 const v=new SkyView({ra,dec});
 for(const [x,y] of [[500,200],[350,100],[700,320]]){
  const c=v.unproject(x,y),p=v.project(c.ra,c.dec);assert(Math.hypot(p.x-x,p.y-y)<1e-7);
  const q=d3.geo.gnomonic().rotate([-ra*15,-dec]).scale(v.scale).translate([500,200])([c.ra*15,c.dec]);
  assert(Math.hypot(1000-q[0]-x,q[1]-y)<1e-7,'D3 alinhado com estrelas e campo');
 }
 const before=v.frameSize(10,1.5);v.zoom(.5);assert(v.frameSize(10,1.5).width>before.width*2);v.fitField(10,1.5);assert(v.frameSize(10,1.5).height<=400*.72+1e-6);
 v.zoom(1e9);assert.equal(v.fov,150);v.zoom(1e-9);assert.equal(v.fov,.5);
}
const data=require('../frontend/data/planetarium-sky.js'),raw=require('../frontend/data/atlas-catalog.js'),A=require('../frontend/atlas.js');
const cat=new A.Catalog({...raw,objects:[...raw.objects,...data.namedStars]});assert(cat.resolve('Sirius'));assert(cat.resolve('M42'));assert.equal(data.stars.length,15544);
console.log('PASS: projecao esferica, polos/AR, alinhamento D3, zoom, campo angular e catalogo de estrelas');

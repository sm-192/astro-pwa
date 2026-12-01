/* Clock and UI fixtures: no network, GPS writes or hardware. */
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const base=path.join(__dirname,'../frontend');
const SkyClock=require(path.join(base,'sky-time.js'));
let elapsed=100,utc=Date.UTC(2026,11,1,12),observer={utc,positionValid:true,latitude:1,longitude:2,elevation:3};
const clock=new SkyClock(()=>elapsed,()=>utc);
assert.equal(clock.snapshot(observer).utc,utc);
clock.set(utc,60);elapsed+=1000;assert.equal(clock.snapshot(observer).utc,utc+60000);
observer.utc+=5000;assert.equal(clock.snapshot(observer).utc,utc+60000); // Fresh GPS cannot reset planning.
clock.speed(0,observer);elapsed+=5000;assert.equal(clock.snapshot(observer).utc,utc+60000);
clock.speed(-60,observer);elapsed+=1000;assert.equal(clock.snapshot(observer).utc,utc);
clock.reset();assert.equal(clock.snapshot(observer).utc,observer.utc);
for(const t of [NaN,Infinity,Date.UTC(1800,0),Date.UTC(2101,0)])assert.throws(()=>clock.set(t));
assert.throws(()=>clock.speed(1e9,observer));
// GPS position stays real while time changes, including subsequent observer updates.
const rendererContext=vm.createContext({AstroPlanetarium:{SkyView:class{}},skyVisualClock:clock,skyObserver:{snapshot:()=>observer}});
vm.runInContext(fs.readFileSync(path.join(base,'stellarium-renderer.js'),'utf8'),rendererContext);
const renderer=new rendererContext.AstroStellarium.Renderer({});renderer.module={observer:{},core:{},date2MJD:v=>v,_core_update(){}};
clock.set(utc-86400000);renderer.applyObserver(observer);
assert.equal(renderer.module.observer.utc,utc-86400000);assert.equal(renderer.module.observer.latitude,Math.PI/180);
observer={...observer,utc:utc+10000,latitude:3};renderer.applyObserver(observer);
assert.equal(renderer.module.observer.utc,utc-86400000);assert.ok(Math.abs(renderer.module.observer.latitude-3*Math.PI/180)<1e-12);
assert.equal(observer.utc,utc+10000);
// Exercise controls against a minimal DOM; all network access forbidden.
const elements=new Map();function $(id){if(!elements.has(id))elements.set(id,{value:'',textContent:'',listeners:{},classList:{toggle(){}},setAttribute(){},addEventListener(n,f){this.listeners[n]=f;}});return elements.get(id);}
const ui=vm.createContext({skyVisualClock:clock,skyObserver:{snapshot:()=>observer},$,utility:(title,markup,f)=>f(),requestSkyDraw(){},toast(e){throw Error(e);},setInterval(){},document:{hidden:false},planetariumState:{active:true},stellariumState:{active:true},fetch(){throw Error('network forbidden');}});
vm.runInContext(fs.readFileSync(path.join(base,'sky-time-ui.js'),'utf8'),ui);
$('#sky-time').listeners.click();$('#sky-time-now').listeners.click();assert.equal(clock.live,true);
$('#sky-time-prev').listeners.click();assert.equal(clock.live,false);assert.equal(clock.snapshot(observer).utc,observer.utc-86400000);
$('#sky-time-rate').value='3600';$('#sky-time-rate').listeners.change();assert.equal(clock.rate,3600);
$('#sky-time-now').listeners.click();assert.equal(clock.live,true);assert.equal(observer.utc,utc+10000);
console.log('PASS visual time: pause/reverse/speed/GPS return; native renderer isolation; UI controls; invalid dates; no network');

/* DOM fixtures only: no browser server, network or hardware. */
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const button={dataset:{},attrs:{},addEventListener(type,fn){this[type]=fn;},setAttribute(k,v){this.attrs[k]=v;}};
const clock={dataset:{},setAttribute(){},removeAttribute(){}};
const counter={},detail={};let tick,clockTick,mono=0,visibility,fixture={source:'gpsd',simulated:false,state:'awaiting-authorization',used:null,visible:null},failure=false,calls=0;
const document={hidden:false,querySelector(selector){return {'#gps-button':button,'#gps-count':counter,'#gps-detail-status':detail,'#gps-clock':clock}[selector];},addEventListener(type,fn){if(type==='visibilitychange')visibility=fn;}};
const observer=new (require('../frontend/sky-sensors.js').ObserverContext)(()=>1000);
const context={skyObserver:observer,document,AbortController,performance:{now:()=>mono},localStorage:{getItem:()=> 'UTC'},setTimeout,clearTimeout,setInterval(fn,delay){if(delay===5000)tick=fn;else clockTick=fn;return 1;},clearInterval(){},utility(){},fetch:async(url,options)=>{calls++;assert.equal(url,'/pwa/bridge/gps/observer');assert.equal(options.cache,'no-store');if(failure)throw Error();return {ok:true,json:async()=>fixture};}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../frontend/gps-ui.js'),'utf8'),context);
const flush=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
 await flush();assert.equal(counter.textContent,'—/—');assert.equal(button.dataset.state,'awaiting-authorization');
 fixture={source:'gpsd',simulated:false,state:'searching',used:0,visible:7};await tick();assert.equal(counter.textContent,'0/7');assert.equal(button.dataset.state,'searching');
 fixture={...fixture,state:'fix',used:5,fix:3};await tick();assert.equal(counter.textContent,'5/7');assert.equal(button.dataset.state,'fix');assert.match(button.attrs['aria-label'],/em uso\/visíveis/);
 fixture={...fixture,observer:{source:'gpsd',fix:2,latitude:-10,longitude:30,elevation:null,utc:5000,timeSource:'pi-clock'}};await tick();assert.equal(observer.snapshot().source,'gpsd');assert.equal(observer.snapshot().elevation,null);assert.equal(observer.snapshot().positionValid,true);
 assert.throws(()=>context.gpsObserverForControl());
 fixture={...fixture,observer:{...fixture.observer,fix:3,elevation:500,heightEllipsoid:530}};await tick();const control=context.gpsObserverForControl();assert.equal(control.height,530);assert.equal(control.latitude,-10);
 button.click();assert.match(detail.textContent,/5\/7/);
 fixture={...fixture,state:'no-data',used:null,visible:null,observer:null};await tick();assert.equal(counter.textContent,'—/—');assert.equal(button.dataset.state,'no-data');assert.equal(observer.snapshot().positionValid,false);
 failure=true;await tick();assert.equal(counter.textContent,'—/—');assert.equal(button.dataset.state,'unavailable');
 assert.throws(()=>context.gpsObserverForControl());
 document.hidden=true;visibility();let previous=calls;await tick();assert.equal(calls,previous);
 document.hidden=false;failure=false;visibility();await flush();assert.equal(button.dataset.state,'no-data');
 fixture={...fixture,simulated:true,state:'fix',used:99,visible:99};await tick();assert.equal(counter.textContent,'—/—');assert.equal(button.dataset.state,'unavailable');
 fixture={...fixture,simulated:false,state:'fix',fix:3,observer:{source:'gpsd',fix:3,latitude:-10,longitude:30,elevation:500,heightEllipsoid:530,utc:Date.parse('2026-12-15T15:04:05Z'),timeSource:'gpsd'}};
 await tick();assert.equal(clock.textContent,'15:04:05');assert.equal(clock.dataset.live,'true');
 mono+=1000;clockTick();assert.equal(clock.textContent,'15:04:06');
 button.click();assert.equal(clock.textContent,'15:04:06'); // Opening details cannot rewind UTC.
 mono+=16000;clockTick();assert.equal(clock.textContent,'--:--:--');assert.equal(clock.dataset.live,'false');
 console.log('PASS: GPS DOM; real-only counts; zero vs unknown; fix/search; errors; privacy; visibility pause; fixed isolated GET');
})().catch(error=>{console.error(error);process.exitCode=1;});

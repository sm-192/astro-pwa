/* DOM fixtures only: no browser server, network or hardware. */
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const button={dataset:{},attrs:{},addEventListener(type,fn){this[type]=fn;},setAttribute(k,v){this.attrs[k]=v;}};
const counter={},detail={};let tick,visibility,fixture={source:'gpsd',simulated:false,state:'awaiting-authorization',used:null,visible:null},failure=false,calls=0;
const document={hidden:false,querySelector(selector){return {'#gps-button':button,'#gps-count':counter,'#gps-detail-status':detail}[selector];},addEventListener(type,fn){if(type==='visibilitychange')visibility=fn;}};
const context={document,AbortController,setTimeout,clearTimeout,setInterval(fn){tick=fn;return 1;},clearInterval(){},utility(){},fetch:async(url,options)=>{calls++;assert.equal(url,'/pwa/bridge/gps');assert.equal(options.cache,'no-store');if(failure)throw Error();return {ok:true,json:async()=>fixture};}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../frontend/gps-ui.js'),'utf8'),context);
const flush=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
 await flush();assert.equal(counter.textContent,'—/—');assert.equal(button.dataset.state,'awaiting-authorization');
 fixture={source:'gpsd',simulated:false,state:'searching',used:0,visible:7};await tick();assert.equal(counter.textContent,'0/7');assert.equal(button.dataset.state,'searching');
 fixture={...fixture,state:'fix',used:5,fix:3};await tick();assert.equal(counter.textContent,'5/7');assert.equal(button.dataset.state,'fix');assert.match(button.attrs['aria-label'],/em uso\/visíveis/);
 button.click();assert.match(detail.textContent,/5\/7/);
 fixture={...fixture,state:'no-data',used:null,visible:null};await tick();assert.equal(counter.textContent,'—/—');assert.equal(button.dataset.state,'no-data');
 failure=true;await tick();assert.equal(counter.textContent,'—/—');assert.equal(button.dataset.state,'unavailable');
 document.hidden=true;visibility();let previous=calls;await tick();assert.equal(calls,previous);
 document.hidden=false;failure=false;visibility();await flush();assert.equal(button.dataset.state,'no-data');
 fixture={...fixture,simulated:true,state:'fix',used:99,visible:99};await tick();assert.equal(counter.textContent,'—/—');assert.equal(button.dataset.state,'unavailable');
 console.log('PASS: GPS DOM; real-only counts; zero vs unknown; fix/search; errors; privacy; visibility pause; fixed isolated GET');
})().catch(error=>{console.error(error);process.exitCode=1;});

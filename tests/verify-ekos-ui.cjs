'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const sandbox={};vm.createContext(sandbox);vm.runInContext(fs.readFileSync(require('node:path').join(__dirname,'../frontend/ekos-ui.js'),'utf8'),sandbox);
const data={schemaVersion:1,source:'ekos-dbus',readOnly:true,commandsEnabled:false,observedAt:100000,kstars:{available:true},ekos:{status:0,indiStatus:0},devices:{known:true,names:[]},modules:{Capture:null,Mount:null,Focus:null,Align:null,Guide:null}};
assert.equal(sandbox.ekosSnapshot(data,100000).ekos.status,0);
assert.equal(sandbox.ekosResponseSnapshot(data,new Date(100000).toUTCString(),50).ekos.status,0);
assert.throws(()=>sandbox.ekosResponseSnapshot(data,new Date(140000).toUTCString(),50));
assert.throws(()=>sandbox.ekosResponseSnapshot(data,null,50));
for(const now of [131000,80000])assert.throws(()=>sandbox.ekosSnapshot(data,now));
for(const mutation of [{commandsEnabled:true},{source:'mock'},{devices:{known:true,names:['x'.repeat(97)]}},{modules:{}}])assert.throws(()=>sandbox.ekosSnapshot({...data,...mutation},100000));
console.log('PASS: stale/future/invalid telemetry rejected; no mixing mock and observed states');
const fixture={...data,devices:{known:true,names:['Mount']},configuration:{version:'3.8.2',profileNames:['Rig'],schedulerStatus:0,schedulerProfile:'Rig'},equipment:[{name:'Mount',propertiesKnown:true,fields:['connected','raHoursEOD'],values:Object.fromEntries(Object.keys(sandbox.EKOS_FIELDS||{}).map(k=>[k,null]))}]};
// Top-level const is intentionally not a property of the VM sandbox.
fixture.equipment[0].values=vm.runInContext('Object.fromEntries(Object.keys(EKOS_FIELDS).map(k=>[k,null]))',sandbox);
fixture.equipment[0].values.connected=true;fixture.equipment[0].values.raHoursEOD=23.99;
assert.equal(sandbox.ekosSnapshot(fixture,100000).equipment[0].values.raHoursEOD,23.99);
for(const value of [NaN,Infinity,25,'<script>']){const copy=structuredClone(fixture);copy.equipment[0].values.raHoursEOD=value;assert.throws(()=>sandbox.ekosSnapshot(copy,100000));}
const phantom=structuredClone(fixture);phantom.equipment[0].name='Unreported';assert.throws(()=>sandbox.ekosSnapshot(phantom,100000));
console.log('PASS: detailed telemetry validated; phantom devices and nonfinite/range/type errors rejected');
const capture={available:true,queueState:'Running',jobCount:2,consistent:true,activeJob:{id:0,total:10,completed:3,exposureSeconds:30,remainingSeconds:12,exposurePercent:60}};
assert.equal(sandbox.ekosSnapshot({...data,capture},100000).capture.activeJob.completed,3);
for(const j of [{...capture.activeJob,completed:11},{...capture.activeJob,remainingSeconds:31},{...capture.activeJob,exposurePercent:101},{...capture.activeJob,id:-1}])assert.throws(()=>sandbox.ekosSnapshot({...data,capture:{...capture,activeJob:j}},100000));
assert.throws(()=>sandbox.ekosSnapshot({...data,capture:{...capture,consistent:false}},100000));
assert.throws(()=>sandbox.ekosSnapshot({...data,capture:{...capture,available:false}},100000));
assert.throws(()=>sandbox.ekosSnapshot({...data,capture:{...capture,jobCount:0}},100000));
assert.throws(()=>sandbox.ekosSnapshot({...data,capture:{...capture,activeJob:{...capture.activeJob,exposurePercent:70}}},100000));
console.log('PASS: observed capture progress validated; inconsistent/invalid counts and impossible durations rejected');

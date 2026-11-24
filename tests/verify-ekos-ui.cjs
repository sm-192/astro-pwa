'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const sandbox={};vm.createContext(sandbox);vm.runInContext(fs.readFileSync(require('node:path').join(__dirname,'../frontend/ekos-ui.js'),'utf8'),sandbox);
const data={schemaVersion:1,source:'ekos-dbus',readOnly:true,commandsEnabled:false,observedAt:100000,kstars:{available:true},ekos:{status:0,indiStatus:0},devices:{known:true,names:[]},modules:{Capture:null,Mount:null,Focus:null,Align:null,Guide:null}};
assert.equal(sandbox.ekosSnapshot(data,100000).ekos.status,0);
for(const now of [131000,80000])assert.throws(()=>sandbox.ekosSnapshot(data,now));
for(const mutation of [{commandsEnabled:true},{source:'mock'},{devices:{known:true,names:['x'.repeat(97)]}},{modules:{}}])assert.throws(()=>sandbox.ekosSnapshot({...data,...mutation},100000));
console.log('PASS: stale/future/invalid telemetry rejected; no mixing mock and observed states');

'use strict';
// Simulated DOM and HTTP only: never connects to the Pi.
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const nodes=new Map(),events={},posts=[];
function element(){return {hidden:false,open:false,checked:true,disabled:false,textContent:'',
 set innerHTML(value){for(const m of value.matchAll(/id="([^"]+)"/g))nodes.set('#'+m[1],element());},
 before(){},setAttribute(){},addEventListener(name,fn){this[name]=fn;},
 querySelector(key){const id='dialog-'+key;if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);},
 showModal(){this.open=true;},close(){this.open=false;}};}
const $=id=>{if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);};
let dialog,desiredAngle=25;
const snapshot={csrf:'fixture',state:'idle',error:null,controlEpoch:4,rotatorEnabled:true,
 native:{connected:true,driverReady:true,moving:false,tracking:false,rotator:{supported:true,zeroSupported:true,angle:35,state:'Ok'}}};
const context={$,URL,location:{href:'http://fixture.invalid/pwa/'},crypto:require('node:crypto').webcrypto,
 AbortSignal,setTimeout,setInterval(){},state:{},rotation:{desiredAngle:25},rotationDegrees:String,
 desired(value){desiredAngle=value;},document:{hidden:false,body:{append(e){dialog=e;}},
 createElement:element,addEventListener(name,fn){events[name]=fn;}},window:{addEventListener(){}},
 async fetch(url,options={}){if(options.method==='POST'){posts.push({url,body:JSON.parse(options.body)});snapshot.native.rotator.angle=0;snapshot.rotatorEnabled=false;return {ok:true,json:async()=>({ok:true,accepted:true})};}
 return {ok:true,json:async()=>structuredClone(snapshot)};}};
vm.runInNewContext(fs.readFileSync(require('node:path').join(__dirname,'../frontend/rotator-ui.js'),'utf8'),context);
(async()=>{
 events.DOMContentLoaded();await new Promise(r=>setTimeout(r,10));
 assert.equal($('#rotator-zero').disabled,false);
 $('#rotator-zero').onclick();assert.equal(dialog.open,true);
 dialog.querySelector('[data-zero-cancel]').onclick();assert.equal(dialog.open,false);assert.equal(posts.length,0);
 $('#rotator-zero').onclick();dialog.querySelector('[data-zero-accept]').onclick();
 await new Promise(r=>setTimeout(r,20));
 assert.equal(posts.length,1);assert.ok(posts[0].url.endsWith('/rotator-zero'));
 assert.equal(posts[0].body.zeroConfirm,'DEFINIR ZERO');assert.equal(posts[0].body.epoch,4);
 assert.equal(desiredAngle,0);assert.equal($('#rotator-zero').disabled,false);
 console.log('PASS zero modal: cancel has no POST; explicit acceptance, epoch, confirmed planning zero; mock HTTP only');
})().catch(error=>{console.error(error);process.exitCode=1;});

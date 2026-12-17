/* No browser server/hardware. Only local fixtures for battery and shutdown UI. */
const fs=require('fs'),path=require('path'),vm=require('vm'),assert=require('assert/strict');
const nodes=new Map(),events={},requests=[],toasts=[];let timer,markup='',camera={source:'ekos-camera',queueState:'Idle',run:null,capabilities:{exposureBusy:false}};
function node(){return {textContent:'',value:'',hidden:false,disabled:false,title:'',attrs:{},listeners:{},style:{setProperty(){}},classList:{toggle(){}},setAttribute(k,v){this.attrs[k]=v;},querySelector(){return this.small||(this.small=node());},addEventListener(k,v){this.listeners[k]=v;}};}
for(const id of ['battery-button','battery-percent','battery-fill','battery-bolt','system-power-button','power-dialog','power-dialog-message','power-dialog-note','power-dialog-confirm','power-dialog-cancel'])nodes.set('#'+id,node());
const dialog=nodes.get('#power-dialog');dialog.open=false;dialog.showModal=()=>{dialog.open=true;};dialog.close=()=>{dialog.open=false;};
let status={schemaVersion:1,source:'astro-power',available:true,connected:false,simulated:true,battery:null,phase:'idle',lastValidAt:null,realShutdownEnabled:false};
const ctx=vm.createContext({console,Date,Math,Object,Number,JSON,Boolean,Array,Uint8Array,AbortSignal,
 crypto:require('crypto').webcrypto,document:{hidden:false,addEventListener(k,f){events[k]=f;}},
 $:id=>nodes.get(id)||null,toast:t=>toasts.push(t),
 setInterval:f=>(timer=f,1),clearInterval(){},
 utility(t,m,f){markup=m;for(const id of m.matchAll(/id="([^"]+)"/g))nodes.set('#'+id[1],node());f();},
 fetch:async(url,options={})=>{requests.push({url,options});if(url.endsWith('/camera')&&camera===null)throw Error('offline');return {ok:true,json:async()=>url.endsWith('/camera')?camera:url.endsWith('/status')?status:url.endsWith('/session')?{csrf:'fixture'}:{ok:true,accepted:true,simulated:true}};}
});
const base=path.join(__dirname,'../frontend');vm.runInContext(fs.readFileSync(path.join(base,'battery.js'),'utf8'),ctx);vm.runInContext(fs.readFileSync(path.join(base,'battery-ui.js'),'utf8'),ctx);
const flush=()=>new Promise(r=>setImmediate(r));
(async()=>{
 await flush();assert.equal(nodes.get('#battery-percent').textContent,'—%');assert.equal(nodes.get('#battery-button').small.textContent,'SIM');
 status={...status,connected:true,battery:{percent:70,voltage:11.7,averageCellVoltage:3.9,state:'normal'},lastValidAt:1000,indicators:{gpsFix:3,mount:2}};
 await timer();assert.equal(nodes.get('#battery-percent').textContent,'70% 11.70V');
 ctx.powerControl.open();await flush();assert(markup.includes('nao mede cada celula')&&markup.includes('Sem estimativa de autonomia'));
 assert(nodes.get('#power-status').textContent.includes('SIMULACAO'));assert(nodes.get('#power-indicators').textContent.includes('3D'));
 await nodes.get('#power-shutdown').listeners.click();assert(dialog.open);assert.equal(nodes.get('#power-dialog-message').textContent,'Deseja mesmo desligar o sistema?');
 nodes.get('#power-dialog-cancel').listeners.click();assert(!dialog.open);assert.equal(requests.filter(r=>r.options.method==='POST').length,0);
 for(const state of ['Running','Paused','PausePending','Waiting','Suspended']){
  camera={source:'ekos-camera',queueState:state};await nodes.get('#system-power-button').listeners.click();assert(nodes.get('#power-dialog-message').textContent.startsWith('Há capturas em andamento.'));nodes.get('#power-dialog-cancel').listeners.click();
 }
 camera={source:'ekos-camera',capabilities:{exposureBusy:true}};await nodes.get('#system-power-button').listeners.click();assert(nodes.get('#power-dialog-message').textContent.startsWith('Há capturas'));nodes.get('#power-dialog-cancel').listeners.click();
 camera=null;await nodes.get('#system-power-button').listeners.click();assert(nodes.get('#power-dialog-note').textContent.includes('Não foi possível verificar'));nodes.get('#power-dialog-cancel').listeners.click();
 assert(!markup.includes('power-confirm'));camera={source:'ekos-camera',queueState:'Idle'};await nodes.get('#system-power-button').listeners.click();await nodes.get('#power-dialog-confirm').listeners.click();await flush();assert(!dialog.open);
 const posts=requests.filter(r=>r.options.method==='POST');assert.equal(posts.length,1);assert.equal(posts[0].url,'/pwa/bridge/power/shutdown');assert.equal(posts[0].options.headers['X-Astroberry-CSRF'],'fixture');
 assert(toasts.some(t=>t.includes('Pi continua ligado')));
 status={...status,simulated:false,realShutdownEnabled:false};await timer();assert(nodes.get('#power-shutdown').disabled);
 status={...status,realShutdownEnabled:true,boardEnabled:false,connected:false,battery:null};await timer();assert(!nodes.get('#power-shutdown').disabled);assert(nodes.get('#power-connection').textContent.includes('nao corta a alimentacao'));
 status={...status,connected:false,battery:null};await timer();assert.equal(nodes.get('#battery-percent').textContent,'—%');
 status={...status,phase:'preparing',simulated:false};await timer();assert.equal(nodes.get('#battery-percent').textContent,'Desligando...');
 status={...status,available:false,phase:'unavailable'};await timer();assert(nodes.get('#power-status').textContent.includes('confirme fisicamente'));
 status={...status,available:true,realShutdownEnabled:true,phase:'failed',failureStage:'poweroff'};await timer();
 assert(!nodes.get('#power-shutdown').disabled);assert(nodes.get('#power-status').textContent.includes('poweroff'));
 await nodes.get('#system-power-button').listeners.click();assert(dialog.open);nodes.get('#power-dialog-cancel').listeners.click();
 assert(!requests.some(r=>r.url.includes('/cut')));
 console.log('PASS Power UI: absent board, SIM label, voltage/estimate/mean, confirmed isolated CSRF shutdown, real disabled, no cut route');
})().catch(e=>{console.error(e);process.exitCode=1;});

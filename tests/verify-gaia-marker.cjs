'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
async function check(status,body){
 let request,source=null;class Request{constructor(){request=this;}open(method,url){this.method=method;this.url=url;}send(){this.status=status;this.responseText=body;queueMicrotask(()=>this.onload());}}
 const context={XMLHttpRequest:Request,AstroPlanetarium:{SkyView:class{}}};vm.createContext(context);vm.runInContext(fs.readFileSync(path.join(__dirname,'../frontend/stellarium-renderer.js'),'utf8'),context);
 const r=new context.AstroStellarium.Renderer(null);r.module={core:{stars:{addDataSource:arg=>source=arg}}};await r.loadGaia('http://local/pwa/vendor/stellarium/');
 assert.equal(request.method,'GET');assert.equal(request.url,'http://local/pwa/vendor/stellarium/skydata/gaia16/READY.json');return {r,source};
}
(async()=>{
 for(const [status,body] of [[404,'missing'],[200,'{}'],[200,'{bad'],[200,JSON.stringify({complete:false})],[200,JSON.stringify({complete:true,band:'Gaia G',magnitudeLimit:16,starCount:0})]]){const {r,source}=await check(status,body);assert.equal(r.gaiaAvailable,false);assert.equal(source,null);}
 const {r,source}=await check(200,JSON.stringify({complete:true,band:'Gaia G',magnitudeLimit:16,starCount:1000}));assert(r.gaiaAvailable);assert.equal(source.key,'gaia');assert.equal(source.url,'http://local/pwa/vendor/stellarium/skydata/gaia16');
 console.log('PASS: marcador Gaia local, pacote ausente/invalido nao promete profundidade, fonte nativa somente apos pacote completo');
})().catch(e=>{console.error(e);process.exitCode=1;});

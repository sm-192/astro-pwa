/* Lookup exato no catálogo local do KStars. Nenhum comando de equipamento. */
'use strict';
let kstarsSearchTimer=null,kstarsSearchRequest=null,kstarsSearchGeneration=0;
function kstarsCatalogRecord(data){
 if(!data||data.schemaVersion!==1||data.source!=='KStars'||data.frame!=='J2000'||data.readOnly!==true||data.commandsEnabled!==false)throw Error('Resposta KStars inválida.');
 const r=data.object;if(r===null)return null;
 const text=(s,max)=>typeof s==='string'&&s.length>0&&s.length<=max&&!/[\x00-\x1f]/.test(s);
 if(!r||r.source!=='KStars'||r.frame!=='J2000'||!text(r.id,86)||!r.id.startsWith('KSTARS:')||!text(r.designation,80)||!text(r.name,160)||!text(r.type,32)||!Array.isArray(r.aliases)||r.aliases.length>8||!r.aliases.every(s=>text(s,160))||!Number.isFinite(r.ra)||r.ra<0||r.ra>=24||!Number.isFinite(r.dec)||Math.abs(r.dec)>90||!(r.magnitude===null||Number.isFinite(r.magnitude)&&r.magnitude>=-30&&r.magnitude<=40))throw Error('Objeto KStars inválido.');
 return {id:r.id,designation:r.designation,name:r.name,aliases:r.aliases.slice(),ra:r.ra,dec:r.dec,type:r.type,magnitude:r.magnitude,size:'',source:'KStars',frame:'J2000'};
}
function queryKStars(query,onRecord){
 clearTimeout(kstarsSearchTimer);kstarsSearchRequest?.abort();const generation=++kstarsSearchGeneration;
 if(query.length<2||query.length>80||location.protocol==='file:')return;
 kstarsSearchTimer=setTimeout(async()=>{
  const controller=new AbortController();kstarsSearchRequest=controller;const timeout=setTimeout(()=>controller.abort(),4500);
  try{
   const url=new URL('bridge/catalog',document.baseURI);url.searchParams.set('q',query);
   if(url.origin!==location.origin||!url.pathname.startsWith('/pwa/'))return;
   const response=await fetch(url,{method:'GET',cache:'no-store',redirect:'error',signal:controller.signal});
   if(!response.ok)return;
   const record=kstarsCatalogRecord(await response.json());
   if(record&&generation===kstarsSearchGeneration)onRecord(record);
  }catch{}finally{clearTimeout(timeout);}
 },300);
}

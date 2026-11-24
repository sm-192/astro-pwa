/* Catálogo e estado do Atlas. Apenas dados locais e GoTo do MockBridge. */
(function(root){
 'use strict';
 const TYPE_NAMES={native:'Objeto do Stellarium',planet:'Planeta',star:"Estrela",gg:'Aglomerado de galáxias',g:'Galáxia',s:'Galáxia espiral',s0:'Galáxia lenticular',sd:'Galáxia anã',i:'Galáxia irregular',e:'Galáxia elíptica',oc:'Aglomerado aberto',gc:'Aglomerado globular',dn:'Nebulosa escura',bn:'Nebulosa brilhante',sfr:'Região de formação estelar',rn:'Nebulosa de reflexão',en:'Nebulosa de emissão',pn:'Nebulosa planetária',snr:'Remanescente de supernova'};
 const popular=['NGC 1976','NGC 224','IC 4604','NGC 3372','NGC 5139','NGC 104','NGC 2070','NGC 6611','NGC 1952','NGC 6205'];
 function normalize(value){
  let text=String(value??'').trim().toLowerCase().replace(/ρ/g,'rho').replace(/ω/g,'omega').replace(/η/g,'eta').normalize('NFD').replace(/[\u0300-\u036f]/g,'');
  const id=text.match(/^(m|ngc|ic)\s*0*(\d+)([a-z]?)$/);
  if(id)return id[1]+Number(id[2])+id[3];
  return text.replace(/[^a-z0-9]/g,'');
 }
 function group(type){if(type==='star')return 'star';return ['g','s','s0','sd','i','e','gg'].includes(type)?'galaxy':['oc','gc'].includes(type)?'cluster':['dn','bn','sfr','rn','en','pn','snr'].includes(type)?'nebula':'other';}
 function formatRA(value){
  if(!Number.isFinite(value)||value<0||value>=24)throw Error('AR inválida.');
  const total=Math.round(value*3600)%86400;
  return String(Math.floor(total/3600)).padStart(2,'0')+'h '+String(Math.floor(total/60)%60).padStart(2,'0')+'m '+String(total%60).padStart(2,'0')+'s';
 }
 function formatDec(value){
  if(!Number.isFinite(value)||value< -90||value>90)throw Error('DEC inválida.');
  const n=Math.round(Math.abs(value)*3600);
  return (value<0?'−':'+')+String(Math.floor(n/3600)).padStart(2,'0')+'° '+String(Math.floor(n/60)%60).padStart(2,'0')+'′ '+String(n%60).padStart(2,'0')+'″';
 }
 function target(record){const value={id:record.id,designation:record.designation,name:record.name,ra:record.ra,dec:record.dec,type:record.type,magnitude:record.magnitude,size:record.size};if(record.source&&record.frame){value.source=record.source;value.frame=record.frame;}return value;}
 class Catalog{
  constructor(data){
   this.metadata={...data.metadata};this.records=[];this.byId=new Map();this.aliases=new Map();this.transient=new Map();
   for(const row of data.objects){
    if(this.byId.has(row.id)||!Number.isFinite(row.ra)||row.ra<0||row.ra>=24||!Number.isFinite(row.dec)||Math.abs(row.dec)>90)throw Error('Catálogo inconsistente.');
    const aliases=[...new Set([row.id,row.designation,row.name,...row.aliases])];
    const record=Object.freeze({...row,aliases:Object.freeze(aliases),group:group(row.type),keys:Object.freeze(aliases.map(normalize)),words:aliases.map(normalize).join(' ')});
    this.records.push(record);this.byId.set(record.id,record);
    for(const key of record.keys){if(!this.aliases.has(key))this.aliases.set(key,new Set());this.aliases.get(key).add(record.id);}
   }
   const collator=new Intl.Collator('pt-BR',{numeric:true});
   this.records.sort((a,b)=>{
    const ai=popular.indexOf(a.id),bi=popular.indexOf(b.id);
    if(ai>=0||bi>=0)return (ai<0?999:ai)-(bi<0?999:bi);
    return (a.magnitude??999)-(b.magnitude??999)||collator.compare(a.designation,b.designation);
   });
  }
  get(id){return this.byId.get(id)||this.transient.get(id)||null;}
  addTransient(row){if(this.byId.has(row.id))return this.byId.get(row.id);const checked=new Catalog({metadata:{},objects:[row]}).records[0];this.transient.set(checked.id,checked);return checked;}
  search(query='',filter='',limit=30){
   const key=normalize(query),tokens=String(query).toLowerCase().split(/\s+/).filter(t=>!['de','da','do','dos','das','a','o'].includes(t)).map(normalize).filter(Boolean);
   const matches=[];
   for(const r of [...this.records,...this.transient.values()]){
    if(filter&&r.group!==filter)continue;
    const exact=r.keys.includes(key),prefix=r.keys.some(k=>k.startsWith(key));
    if(key&&!exact&&!prefix&&!tokens.every(t=>r.words.includes(t)))continue;
    matches.push({record:r,rank:key?(exact?0:prefix?1:2):0});
   }
   matches.sort((a,b)=>a.rank-b.rank);
   return {total:matches.length,records:matches.slice(0,Math.max(1,Math.min(100,limit))).map(x=>x.record)};
  }
  resolve(query){
   const ids=this.aliases.get(normalize(query));
   if(ids?.size===1)return this.get([...ids][0]);
   const result=this.search(query);return normalize(query)&&result.total===1?result.records[0]:null;
  }
 }
 class TargetSession{
  constructor(catalog,busy=()=>false){this.catalog=catalog;this.busy=busy;this.selected=null;this.pointed=null;this.pending=false;}
  select(id){
   if(this.busy()||this.pending)throw Error('Conclua ou cancele a captura/GoTo simulado antes de trocar de alvo.');
   const record=this.catalog.get(id);if(!record)throw Error('Alvo não encontrado no catálogo local.');
   if(this.selected?.id!==id||this.selected.ra!==record.ra||this.selected.dec!==record.dec){this.selected=Object.freeze(target(record));this.pointed=null;}
   return {...this.selected};
  }
  async goto(adapter){
   if(this.busy()||this.pending)throw Error('Aguarde o fim da operação simulada.');
   if(!this.selected)throw Error('Selecione um alvo primeiro.');
   if(adapter?.simulated!==true||typeof adapter.gotoTarget!=='function')throw Error('Somente MockBridge é permitido nesta versão.');
   this.pending=true;
   try{
    const result=await adapter.gotoTarget({...this.selected});
    if(result?.simulated!==true||result.id!==this.selected.id||!Number.isFinite(result.ra)||result.ra<0||result.ra>=24||!Number.isFinite(result.dec)||Math.abs(result.dec)>90)throw Error('Resposta simulada inválida.');
    this.pointed=Object.freeze({...this.selected,ra:result.ra,dec:result.dec,simulated:true});
    return {...this.pointed};
   }finally{this.pending=false;}
  }
 }
 const api=Object.freeze({Catalog,TargetSession,normalize,formatRA,formatDec,TYPE_NAMES,target});root.AstroAtlas=api;
 if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);

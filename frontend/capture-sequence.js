/* Motor de sequência do MockBridge. Apenas tempo e metadados, sem imagens/arquivos/hardware. */
(function(root){
  'use strict';
  function settings(value){
    const exposure=Number(value.exposure),quantity=Number(value.quantity),iso=Number(value.iso);
    if(!Number.isFinite(exposure)||exposure<.001||exposure>3600)throw Error('Exposição entre 0,001 e 3600 segundos.');
    if(!Number.isInteger(quantity)||quantity<1||quantity>999)throw Error('Quantidade entre 1 e 999 imagens.');
    if(!Number.isInteger(iso)||iso<50||iso>6400)throw Error('ISO fictício inválido.');
    const format=value.format||'FITS',frameType=value.frameType||'LIGHT';
    if(!['FITS','RAW','JPEG'].includes(format))throw Error('Formato simulado inválido.');
    if(!['LIGHT','DARK','FLAT','BIAS'].includes(frameType))throw Error('Tipo de quadro simulado inválido.');
    let target=null;
    if(value.target){
      const t=value.target;
      if(typeof t.id!=='string'||!t.id||t.id.length>80||typeof t.name!=='string'||!t.name||t.name.length>160||!Number.isFinite(t.ra)||t.ra<0||t.ra>=24||!Number.isFinite(t.dec)||Math.abs(t.dec)>90)throw Error('Alvo da sessão inválido.');
      target=Object.freeze({id:t.id,name:t.name,designation:String(t.designation||t.id).slice(0,80),ra:t.ra,dec:t.dec});
    }
    return Object.freeze({exposure,quantity,iso,format,frameType,target,profile:String(value.profile||'Perfil simulado').slice(0,80),camera:String(value.camera||'Câmera simulada').slice(0,80)});
  }
  class MockCaptureSequence{
    constructor({clock=()=>performance.now(),wallClock=()=>Date.now()}={}){
      this.simulated=true;this.clock=clock;this.wallClock=wallClock;this.status='idle';this.config=null;
      this.completed=0;this.elapsed=0;this.anchor=null;this.run=0;this.records=[];this.revision=0;
    }
    get active(){return this.status==='running'||this.status==='paused';}
    start(value){
      if(this.active)throw Error('Conclua ou cancele a sequência atual antes de iniciar outra.');
      const config=settings(value),now=this.clock();
      if(!Number.isFinite(now))throw Error('Relógio da simulação inválido.');
      this.config=config;this.completed=0;this.elapsed=0;this.anchor=now;this.run++;this.status='running';
      return this.snapshot();
    }
    tick(now=this.clock()){
      if(this.status!=='running')return this.snapshot();
      if(!Number.isFinite(now))throw Error('Relógio da simulação inválido.');
      this.elapsed+=Math.max(0,now-this.anchor);this.anchor=Math.max(this.anchor,now);
      const perFrame=this.config.exposure*1000,total=perFrame*this.config.quantity;
      this.elapsed=Math.min(this.elapsed,total);
      const finished=Math.min(this.config.quantity,Math.floor((this.elapsed+1e-7)/perFrame));
      for(let n=this.completed+1;n<=finished;n++){
        this.records.push(Object.freeze({id:this.run+'-'+n,run:this.run,index:n,exposure:this.config.exposure,iso:this.config.iso,format:this.config.format,frameType:this.config.frameType,target:this.config.target,profile:this.config.profile,camera:this.config.camera,simulated:true,timestamp:this.wallClock()}));
        this.revision++;
      }
      this.records=this.records.slice(-200);this.completed=finished;
      if(this.completed===this.config.quantity){this.status='completed';this.anchor=null;}
      return this.snapshot();
    }
    pause(){
      if(this.status!=='running')return this.snapshot();
      this.tick();
      if(this.status==='running'){this.status='paused';this.anchor=null;}
      return this.snapshot();
    }
    resume(){
      if(this.status!=='paused')return this.snapshot();
      const now=this.clock();if(!Number.isFinite(now))throw Error('Relógio da simulação inválido.');
      this.anchor=now;this.status='running';return this.snapshot();
    }
    cancel(){
      if(!this.active)return this.snapshot();
      if(this.status==='running')this.tick();
      if(this.active){this.status='cancelled';this.elapsed=this.completed*this.config.exposure*1000;this.anchor=null;}
      return this.snapshot();
    }
    history(){return this.records.map(record=>({...record,target:record.target?{...record.target}:null}));}
    snapshot(){
      const total=this.config?this.config.exposure*this.config.quantity*1000:0;
      const frameElapsed=this.config&&this.active?Math.max(0,this.elapsed-this.completed*this.config.exposure*1000)/1000:0;
      const framePercent=this.status==='completed'?100:this.active&&this.config?Math.min(100,frameElapsed/this.config.exposure*100):0;
      return {simulated:true,status:this.status,active:this.active,run:this.run,completed:this.completed,quantity:this.config?.quantity||0,remainingCount:Math.max(0,(this.config?.quantity||0)-this.completed),framePercent,exposure:this.config?.exposure||0,elapsed:this.elapsed/1000,remaining:Math.max(0,total-this.elapsed)/1000,percent:total?Math.min(100,this.elapsed/total*100):0,frameElapsed,historyRevision:this.revision,config:this.config?{...this.config,target:this.config.target?{...this.config.target}:null}:null};
    }
  }
  const api=Object.freeze({MockCaptureSequence,settings});root.AstroCapture=api;
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);

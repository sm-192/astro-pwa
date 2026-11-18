/* Motor Stellarium local; sem conexão ou comandos de montagem. */
(function(root){
 'use strict';
 const S=root.AstroPlanetarium,R=Math.PI/180;
 class Renderer{
  constructor(canvas){this.canvas=canvas;this.module=null;this.status='idle';this.promise=null;this.key=null;this.frames=0;}
  ensure(){
   if(this.promise)return this.promise;
   this.status='loading';
   this.promise=new Promise((resolve,reject)=>{
    if(!root.WebAssembly||!this.canvas.getContext('webgl')){this.status='failed';reject(Error('WebGL/WebAssembly indisponível neste navegador.'));return;}
    const base=new URL('vendor/stellarium/',document.baseURI).href;
    const timer=setTimeout(()=>fail(Error('Tempo de carregamento do Stellarium excedido.')),20000);
    const fail=error=>{if(this.status==='ready')return;clearTimeout(timer);this.status='failed';reject(error instanceof Error?error:Error(String(error)));};
    try{
     const loaded=root.StelWebEngine({canvas:this.canvas,autoRender:false,wasmFile:base+'stellarium-web-engine.wasm',onAbort:fail,onReady:m=>{
      try{
       this.module=m;const c=m.core,o=m.observer;c.time_speed=0;o.utc=m.date2MJD(Date.now());o.latitude=0;o.longitude=0;o.elevation=0;
       c.projection=1;c.mount_frame=m.FRAME_ICRF;c.atmosphere.visible=false;c.landscapes.visible=false;c.cardinals.visible=false;c.dss.visible=false;
       c.skycultures.addDataSource({url:base+'skydata/skycultures/western',key:'western'});c.stars.addDataSource({url:base+'skydata/stars'});c.dsos.addDataSource({url:base+'skydata/dso'});c.milkyway.addDataSource({url:base+'skydata/surveys/milkyway'});
       c.constellations.images_visible=false;c.constellations.bounds_visible=false;
       this.status='ready';clearTimeout(timer);resolve(this);
      }catch(error){fail(error);}
     }});if(loaded&&typeof loaded.catch==='function')loaded.catch(fail);
    }catch(error){fail(error);}
   });return this.promise;
  }
  synchronize(view){
   if(this.status!=='ready')return;
   const key=[view.ra,view.dec,view.fov,view.width,view.height].join('|');if(this.key===key)return;this.key=key;
   const m=this.module,c=m.core,o=m.observer;
   c.fov=view.width>=view.height?2*Math.atan(Math.tan(view.fov*R/2)*view.height/view.width):view.fov*R;
   m._core_update();o.roll=0;
   const v=S.vector(view.ra,view.dec);m.lookAt(m.convertFrame(o,'ASTROM','MOUNT',[...v,0]),0);m._core_update();
   // Orientar o norte celeste para cima usando o referencial do próprio motor.
   const a=view.ra*15*R,d=view.dec*R,n=[-Math.cos(a)*Math.sin(d),-Math.sin(a)*Math.sin(d),Math.cos(d)];
   const nearby=v.map((x,i)=>x+n[i]*.0001),length=Math.hypot(...nearby),north=nearby.map(x=>x/length);
   const first=m.convertFrame(o,'ASTROM','VIEW',[...north,0]),roll=Math.atan2(first[0],first[1]);o.roll=roll;m._core_update();
   const check=m.convertFrame(o,'ASTROM','VIEW',[...north,0]);if(Math.abs(check[0])>Math.abs(first[0])+1e-10){o.roll=-roll;m._core_update();}
  }
  render(view,layers){
   this.synchronize(view);const m=this.module,c=m.core,ratio=Math.min(devicePixelRatio||1,1.5);
   const w=Math.round(view.width*ratio),h=Math.round(view.height*ratio);if(this.canvas.width!==w)this.canvas.width=w;if(this.canvas.height!==h)this.canvas.height=h;
   c.constellations.lines_visible=layers.lines;c.constellations.labels_visible=layers.names;c.stars.hints_visible=layers.names;c.milkyway.visible=layers.milkyWay;c.lines.equatorial.visible=layers.grid;
   m._core_update();m._core_render(view.width,view.height,ratio);this.frames++;
  }
 }
 class View extends S.SkyView{
  constructor(options,renderer){super(options);this.renderer=renderer;this.refresh();}
  refresh(){super.refresh();if(this.renderer)this.renderer.synchronize(this);}
  projectVector(v){
   const coarse=super.projectVector(v);if(!coarse)return null;
   const m=this.renderer?.module;if(!m)return coarse;
   const p=m.convertFrame(m.observer,'ASTROM','VIEW',[v[0],v[1],v[2],0]);if(p[2]>=-.015)return null;
   return {x:this.width/2+this.scale*p[0]/-p[2],y:this.height/2-this.scale*p[1]/-p[2]};
  }
  unproject(x,y){
   const m=this.renderer?.module;if(!m)return super.unproject(x,y);
   const v=[(x-this.width/2)/this.scale,-(y-this.height/2)/this.scale,-1,0],length=Math.hypot(...v.slice(0,3));
   const p=m.convertFrame(m.observer,'VIEW','ASTROM',[v[0]/length,v[1]/length,v[2]/length,0]);return S.coordinates(p.slice(0,3));
  }
 }
 root.AstroStellarium=Object.freeze({Renderer,View});
})(globalThis);

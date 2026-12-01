/* Motor Stellarium local; sem conexão ou comandos de montagem. */
(function(root){
 'use strict';
 const S=root.AstroPlanetarium,R=Math.PI/180;
 function renderScale(width,height,dpr,maxSize=16384){if(!(width>0&&height>0))return 1;return Math.max(.25,Math.min(Math.max(1,Number(dpr)||1),maxSize/width,maxSize/height,Math.sqrt(8388608/(width*height))));}
 class Renderer{
  constructor(canvas){this.canvas=canvas;this.module=null;this.status='idle';this.promise=null;this.key=null;this.frames=0;this.gaiaAvailable=false;}
  loadGaia(base){
   return new Promise(resolve=>{
    // Only a fixed local marker; never an online catalogue or equipment endpoint.
    const request=new XMLHttpRequest();request.open('GET',base+'skydata/gaia16/READY.json');request.timeout=8000;
    request.onload=()=>{try{const ready=JSON.parse(request.responseText);if(request.status===200&&ready.complete===true&&ready.band==='Gaia G'&&ready.magnitudeLimit===16&&ready.starCount>0){this.module.core.stars.addDataSource({url:base+'skydata/gaia16',key:'gaia'});this.gaiaAvailable=true;this.gaiaInfo=ready;}}catch{}resolve();};
    request.onerror=request.ontimeout=()=>resolve();request.send();
   });
  }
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
       this.module=m;const c=m.core,o=m.observer;c.time_speed=1;o.utc=m.date2MJD(Date.now());o.latitude=0;o.longitude=0;o.elevation=0;
       c.projection=2;c.mount_frame=m.FRAME_OBSERVED;c.atmosphere.visible=false;c.landscapes.visible=false;c.cardinals.visible=false;c.dss.visible=false;
       c.skycultures.addDataSource({url:base+'skydata/skycultures/western',key:'western'});c.stars.addDataSource({url:base+'skydata/stars-deep'});c.dsos.addDataSource({url:base+'skydata/dso'});c.milkyway.addDataSource({url:base+'skydata/surveys/milkyway'});
       c.dss.addDataSource({url:base+'skydata/surveys/dss'});c.dss.visible=true;
       c.landscapes.addDataSource({url:base+'skydata/landscapes/guereins',key:'guereins'});c.constellations.images_visible=false;c.constellations.bounds_visible=false;
       this.loadGaia(base).then(()=>{if(this.status==='failed')return;this.status='ready';clearTimeout(timer);resolve(this);});
      }catch(error){fail(error);}
     }});if(loaded&&typeof loaded.catch==='function')loaded.catch(fail);
    }catch(error){fail(error);}
   });return this.promise;
  }
  setHorizontalFov(view,fov){this.module.core.fov=view.width>=view.height?4*Math.atan(Math.tan(fov*R/4)*view.height/view.width):fov*R;}
  center(view,ra,dec){const m=this.module;m._core_update();m.lookAt(m.convertFrame(m.observer,'ASTROM','MOUNT',[...S.vector(ra,dec),0]),0);m._core_update();view.readNative();}
  pointer(id,state,x,y){const m=this.module;m._core_on_mouse(id,state,x,y,1);m._core_update();this.view?.readNative();}
  cancelPointers(points){const m=this.module,o=m.observer,c=m.core,pose={yaw:o.yaw,pitch:o.pitch,roll:o.roll,fov:c.fov},selected=c.selection;selected?.retain();for(const [id,p] of points)this.pointer(id,0,p.x,p.y);o.yaw=pose.yaw;o.pitch=pose.pitch;o.roll=pose.roll;c.fov=pose.fov;c.selection=selected;selected?.destroy();m._core_update();this.view?.readNative();}
  zoomAt(factor,x,y){if(!(factor>0&&Number.isFinite(factor)))return;const m=this.module;m._core_on_zoom(1/factor,x,y);m._core_update();this.view?.readNative();}
  getPose(){const m=this.module,convert=v=>m.convertFrame(m.observer,'VIEW','MOUNT',[...v,0]).slice(0,3);return {right:convert([1,0,0]),up:convert([0,1,0]),direction:convert([0,0,-1])};}
  applyPose(pose){const m=this.module,o=m.observer;m.lookAt(pose.direction,0);o.roll=0;m._core_update();const up=m.convertFrame(o,'MOUNT','VIEW',[...pose.up,0]),angle=Math.atan2(up[0],up[1]);o.roll=angle;m._core_update();const check=m.convertFrame(o,'MOUNT','VIEW',[...pose.up,0]);if(Math.abs(check[0])>Math.abs(up[0])+1e-10){o.roll=-angle;m._core_update();}this.view?.readNative();}
  applyObserver(state){const m=this.module,o=m.observer;if(state.positionValid){o.latitude=state.latitude*R;o.longitude=state.longitude*R;o.elevation=Number.isFinite(state.elevation)?state.elevation:0;}o.utc=m.date2MJD(root.skyVisualClock?root.skyVisualClock.snapshot(state).utc:state.utc);m.core.time_speed=root.skyVisualClock?0:1;m._core_update();this.view?.readNative();}
  render(view,layers){
   const m=this.module,c=m.core,ratio=this.scale(view.width,view.height);
   if(root.skyVisualClock){const observer=typeof skyObserver!=='undefined'?skyObserver.snapshot():null;m.observer.utc=m.date2MJD(root.skyVisualClock.snapshot(observer).utc);c.time_speed=0;}
   const w=Math.round(view.width*ratio),h=Math.round(view.height*ratio);if(this.canvas.width!==w)this.canvas.width=w;if(this.canvas.height!==h)this.canvas.height=h;
   c.dss.visible=layers.dss!==false;c.constellations.lines_visible=layers.lines;c.constellations.labels_visible=layers.names;c.stars.hints_visible=layers.names;c.dsos.hints_visible=layers.names;c.constellations.images_visible=!!layers.art;c.constellations.bounds_visible=!!layers.bounds;c.atmosphere.visible=!!layers.atmosphere;c.landscapes.visible=!!layers.landscape;c.cardinals.visible=!!layers.landscape;c.milkyway.visible=layers.milkyWay;c.lines.equatorial.visible=layers.grid;
   m._core_update();view.readNative();m._core_render(view.width,view.height,ratio);this.frames++;
  }
  scale(width,height){if(!this.maxRenderSize){const gl=this.canvas.getContext('webgl');this.maxRenderSize=gl?Math.min(gl.getParameter(gl.MAX_RENDERBUFFER_SIZE),...gl.getParameter(gl.MAX_VIEWPORT_DIMS)):16384;}return renderScale(width,height,root.devicePixelRatio,this.maxRenderSize);}
  objectRecord(obj){
   if(!obj)return null;const m=this.module,p=obj.getInfo('radec');if(!Array.isArray(p)||!p.slice(0,3).every(Number.isFinite)||Math.hypot(...p.slice(0,3))===0)return null;
   const pos=S.coordinates(m.convertFrame(m.observer,'ICRF','ASTROM',p).slice(0,3)),data=obj.jsonData||{},names=[...new Set([...(obj.designations()||[]),...(data.names||[])].filter(n=>typeof n==='string').map(n=>n.replace(/^NAME /,'')))];
   let culture=[];try{culture=obj.culturalDesignations()||[];}catch{}
   const name=culture.map(n=>n.name_translated||n.name_english||n.name_native).find(Boolean)||names.find(n=>!/^HIP\s|^HD\s|^HR\s/.test(n))||names[0]||String(obj.id||'Objeto');
   const types=data.types||[],type=types.includes('*')||data.model==='star'?'star':types.includes('Pl')?'planet':types.includes('G')?'g':types.includes('Cl*')?'oc':types.includes('Neb')?'bn':'native';
   const mag=obj.getInfo('vmag');return {id:'STEL:'+String(obj.id||names[0]||obj.v),designation:names.find(n=>/^(HIP|NGC|IC|M|HD|HR)\s?\d/.test(n))||names[0]||name,name,aliases:names,ra:pos.ra,dec:pos.dec,type,magnitude:Number.isFinite(mag)?mag:null,size:'',native:true};
  }
  pick(x,y){if(this.status!=='ready')return null;const m=this.module;m._core_on_mouse(0,1,x,y,1);m._core_on_mouse(0,0,x,y,1);m._core_update();return this.objectRecord(m.core.selection);}
  find(query){if(this.status!=='ready'||String(query).trim().length<2)return null;const obj=this.module.getObj(String(query).trim());if(!obj)return null;try{return this.objectRecord(obj);}finally{obj.destroy();}}
  highlight(record){if(this.status!=='ready')return;for(const name of [...new Set([record.designation,...(record.aliases||[])])].slice(0,8)){const obj=this.module.getObj(name);if(obj){try{this.module.core.selection=obj;}finally{obj.destroy();}return;}}this.module.core.selection=null;}
 }
 class View extends S.SkyView{
  constructor(options,renderer){super(options);this.renderer=renderer;renderer.view=this;renderer.setHorizontalFov(this,this.fov);this.setCenter(this.ra,this.dec);}
  refresh(){super.refresh();this.scale=this.width/(4*Math.tan(this.fov*R/4));}
  readNative(){const m=this.renderer.module,p=m.convertFrame(m.observer,'VIEW','ASTROM',[0,0,-1,0]),c=S.coordinates(p.slice(0,3));this.ra=c.ra;this.dec=c.dec;this.fov=this.width>=this.height?4*Math.atan(Math.tan(m.core.fov/4)*this.width/this.height)/R:m.core.fov/R;this.refresh();}
  setCenter(ra,dec){super.setCenter(ra,dec);if(this.renderer)this.renderer.center(this,this.ra,this.dec);}
  resize(w,h){if(!(w>0&&h>0))return;const fov=this.fov;this.width=w;this.height=h;this.refresh();this.renderer?.setHorizontalFov(this,fov);}
  pan(dx,dy){if(!this.renderer)return super.pan(dx,dy);const r=this.renderer,x=this.width/2,y=this.height/2;r.pointer(99,1,x,y);r.pointer(99,-1,x+dx,y+dy);r.pointer(99,0,x+dx,y+dy);}
  zoom(factor){this.renderer.zoomAt(factor,this.width/2,this.height/2);}
  projectVector(v){const m=this.renderer?.module;if(!m)return super.projectVector(v);const q=m.convertFrame(m.observer,'ASTROM','VIEW',[...v.slice(0,3),0]),z=1-q[2];if(z<1e-8)return null;return {x:this.width/2+this.scale*2*q[0]/z,y:this.height/2-this.scale*2*q[1]/z};}
  unproject(x,y){const m=this.renderer?.module;if(!m)return super.unproject(x,y);const px=(x-this.width/2)/this.scale,py=-(y-this.height/2)/this.scale,q=(px*px+py*py)/4,v=[px/(1+q),py/(1+q),(q-1)/(1+q),0];return S.coordinates(m.convertFrame(m.observer,'VIEW','ASTROM',v).slice(0,3));}
  frameSize(width,ratio){const w=4*this.scale*Math.tan(width*R/4);return {width:w,height:w/ratio};}
  frameOrientation(){const v=S.vector(this.ra,this.dec),a=this.ra*15*R,d=this.dec*R,n=[-Math.cos(a)*Math.sin(d),-Math.sin(a)*Math.sin(d),Math.cos(d)],p=this.projectVector(v.map((x,i)=>x+n[i]*.0001));return p?Math.atan2(p.x-this.width/2,this.height/2-p.y)/R:0;}
  fitField(width,ratio){const height=2*Math.atan(Math.tan(width*R/2)/ratio)/R,scale=Math.min(this.width*.72/(4*Math.tan(width*R/4)),this.height*.72/(4*Math.tan(height*R/4))),fov=4*Math.atan(this.width/(4*scale))/R;this.renderer.setHorizontalFov(this,Math.max(.001,Math.min(185,fov)));this.readNative();}
  fitCoordinates(points){for(let i=0;i<5;i++){const p=points.map(x=>this.project(x.ra,x.dec)).filter(Boolean);const factor=Math.max(...p.map(x=>Math.max(Math.abs(x.x-this.width/2)/(this.width*.36),Math.abs(x.y-this.height/2)/(this.height*.36)))) ;if(factor<=1.01)return;this.zoom(Math.min(2,factor));}}
 }
 root.AstroStellarium=Object.freeze({Renderer,View,renderScale});
})(globalThis);

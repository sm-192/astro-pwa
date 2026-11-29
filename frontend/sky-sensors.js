/* Orientação visual relativa e contrato de observador; nunca controla motores. */
(function(root){
 'use strict';const R=Math.PI/180,dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],normal=v=>{const n=Math.hypot(...v);if(!n)throw Error('Orientação inválida.');return v.map(x=>x/n);};
 function devicePose(alpha,beta,gamma,screenAngle=0){
  if(![alpha,beta,gamma,screenAngle].every(Number.isFinite))return null;
  const a=alpha*R,b=beta*R,g=gamma*R,s=screenAngle*R;
  const rotate=v=>{const x=Math.cos(g)*v[0]+Math.sin(g)*v[2],y=v[1],z=-Math.sin(g)*v[0]+Math.cos(g)*v[2],yy=Math.cos(b)*y-Math.sin(b)*z,zz=Math.sin(b)*y+Math.cos(b)*z;return [Math.cos(a)*x-Math.sin(a)*yy,Math.sin(a)*x+Math.cos(a)*yy,zz];};
  const direction=normal(rotate([0,0,-1])),up=normal(rotate([-Math.sin(s),Math.cos(s),0]));return {direction,up,right:normal(cross(direction,up))};
 }
 class RelativeTracker{
  constructor(){this.reset();}reset(){this.device=null;this.view=null;}
  sample(pose,view){if(!this.device){this.device=pose;this.view=view;}const d=this.device,v=this.view,b=[d.right,d.up,d.direction],a=[v.right,v.up,v.direction],map=x=>normal([0,1,2].map(i=>b.reduce((sum,axis,j)=>sum+dot(axis,x)*a[j][i],0)));return {direction:map(pose.direction),up:map(pose.up)};}
 }
 class ObserverContext{
  constructor(clock=()=>Date.now()){this.clock=clock;this.value=null;this.listeners=new Set();}
  snapshot(){const age=this.value?this.clock()-this.value.receivedAt:0;if(!this.value||this.value.source==='gpsd'&&(age<0||age>15000))return {latitude:null,longitude:null,elevation:null,utc:this.clock(),source:'pending-gpsd',positionValid:false};return {...this.value,utc:this.value.utc+age,positionValid:true};}
  update(data){const unknownHeight=data.source==='gpsd'&&data.elevation===null;if(!['gpsd','manual','simulation'].includes(data.source)||![data.latitude,data.longitude,data.utc].every(Number.isFinite)||!unknownHeight&&!Number.isFinite(data.elevation)||Math.abs(data.latitude)>90||Math.abs(data.longitude)>180||!unknownHeight&&(data.elevation< -500||data.elevation>20000)||data.utc<=0)throw Error('Dados do observador inválidos.');this.value=Object.freeze({latitude:data.latitude,longitude:data.longitude,elevation:data.elevation,utc:data.utc,source:data.source,timeSource:data.timeSource||data.source,fix:data.source==='gpsd'&&[2,3].includes(data.fix)?data.fix:null,heightEllipsoid:data.source==='gpsd'&&Number.isFinite(data.heightEllipsoid)&&data.heightEllipsoid>= -500&&data.heightEllipsoid<=20000?data.heightEllipsoid:null,receivedAt:this.clock()});for(const f of this.listeners)f(this.snapshot());}
  clear(){this.value=null;for(const f of this.listeners)f(this.snapshot());}
  subscribe(f){this.listeners.add(f);f(this.snapshot());return ()=>this.listeners.delete(f);}
 }
 root.AstroSkySensors=Object.freeze({devicePose,RelativeTracker,ObserverContext});if(typeof module!=='undefined'&&module.exports)module.exports=root.AstroSkySensors;
})(globalThis);

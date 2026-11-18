/* Bateria do SISTEMA, nunca do celular. Adaptador local sem hardware. */
(function(root){
 'use strict';
 function presentation(state){
  const known=Number.isFinite(state.percent)&&state.percent>=0&&state.percent<=100;
  const percent=known?Math.round(state.percent):null;
  return Object.freeze({percent,label:known?percent+'%':'—%',color:known?'hsl('+percent*1.2+' 75% 48%)':'#9b9b9b',width:known?26*percent/100:0,low:known&&percent<=20,critical:known&&percent<=10,charging:known&&state.charging===true,simulated:state.simulated===true});
 }
 class MockBattery{
  constructor(){this.state=Object.freeze({percent:null,charging:false,simulated:true,updatedAt:null});this.listeners=new Set();}
  snapshot(){return {...this.state};}
  subscribe(listener){this.listeners.add(listener);listener(this.snapshot());return ()=>this.listeners.delete(listener);}
  setDemo(percent,charging=false){
   if(percent!==null&&(!Number.isFinite(percent)||percent<0||percent>100))throw new RangeError('Carga deve estar entre 0 e 100%.');
   this.state=Object.freeze({percent,charging:percent!==null&&charging===true,simulated:true,updatedAt:percent===null?null:Date.now()});
   for(const listener of this.listeners)listener(this.snapshot());
  }
 }
 const api=Object.freeze({MockBattery,presentation});root.AstroPower=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);

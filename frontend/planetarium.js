/* Geometria esférica do planetário equatorial. Sem DOM, rede ou hardware. */
(function(root){
 'use strict';
 const RAD=Math.PI/180;
 const clamp=(v,min,max)=>Math.max(min,Math.min(max,v));
 function vector(ra,dec){const a=ra*15*RAD,d=dec*RAD,c=Math.cos(d);return [c*Math.cos(a),c*Math.sin(a),Math.sin(d)];}
 function coordinates(v){const length=Math.hypot(...v);return {ra:((Math.atan2(v[1],v[0])/RAD/15)%24+24)%24,dec:Math.asin(clamp(v[2]/length,-1,1))/RAD};}
 class SkyView{
  constructor({ra=5.58814,dec=-5.3911,fov=75,width=1000,height=400}={}){this.width=width;this.height=height;this.fov=clamp(fov,.5,150);this.setCenter(ra,dec);}
  resize(width,height){if(!(width>0&&height>0))return;this.width=width;this.height=height;this.refresh();}
  refresh(){
   const a=this.ra*15*RAD,d=this.dec*RAD;
   this.forward=vector(this.ra,this.dec);this.east=[-Math.sin(a),Math.cos(a),0];this.north=[-Math.cos(a)*Math.sin(d),-Math.sin(a)*Math.sin(d),Math.cos(d)];
   this.scale=this.width/(2*Math.tan(this.fov*RAD/2));
  }
  setCenter(ra,dec){if(!Number.isFinite(ra)||!Number.isFinite(dec)||Math.abs(dec)>90)throw Error('Centro do céu inválido.');this.ra=((ra%24)+24)%24;this.dec=dec;this.refresh();}
  projectVector(v){
   const z=v[0]*this.forward[0]+v[1]*this.forward[1]+v[2]*this.forward[2];if(z<.015)return null;
   const e=v[0]*this.east[0]+v[1]*this.east[1]+v[2]*this.east[2],n=v[0]*this.north[0]+v[1]*this.north[1]+v[2]*this.north[2];
   return {x:this.width/2-this.scale*e/z,y:this.height/2-this.scale*n/z};
  }
  project(ra,dec){return this.projectVector(vector(ra,dec));}
  unproject(x,y){
   const e=-(x-this.width/2)/this.scale,n=-(y-this.height/2)/this.scale;
   return coordinates(this.forward.map((v,i)=>v+e*this.east[i]+n*this.north[i]));
  }
  pan(dx,dy){const c=this.unproject(this.width/2-dx,this.height/2-dy);this.setCenter(c.ra,c.dec);}
  zoom(factor){if(!(factor>0&&Number.isFinite(factor)))return;this.fov=clamp(this.fov*factor,.5,150);this.refresh();}
  frameSize(angularWidth,ratio){const width=2*this.scale*Math.tan(angularWidth*RAD/2);return {width,height:width/ratio};}
  fitField(angularWidth,ratio){
   const tangent=Math.tan(angularWidth*RAD/2),scale=Math.min(this.width*.72/(2*tangent),this.height*.72/(2*tangent/ratio));
   this.fov=clamp(2*Math.atan(this.width/(2*scale))/RAD,.5,150);this.refresh();
  }
 }
 const api=Object.freeze({SkyView,vector,coordinates});root.AstroPlanetarium=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);

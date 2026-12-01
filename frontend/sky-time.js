/* Visual clock only. Never writes the real GPS observer or equipment time. */
(function(root){
 'use strict';
 class SkyClock{
  constructor(monotonic=()=>performance.now(),now=()=>Date.now()){this.monotonic=monotonic;this.now=now;this.live=true;this.anchor=0;this.started=0;this.rate=0;}
  snapshot(observer){return {utc:this.live?(Number.isFinite(observer?.utc)?observer.utc:this.now()):this.anchor+(this.monotonic()-this.started)*this.rate,simulated:!this.live,rate:this.live?1:this.rate};}
  set(utc,rate=0){if(!Number.isFinite(utc)||utc<Date.UTC(1900,0,1)||utc>=Date.UTC(2101,0,1)||!Number.isFinite(rate)||Math.abs(rate)>86400)throw Error('Data ou velocidade fora do intervalo permitido.');this.anchor=utc;this.started=this.monotonic();this.rate=rate;this.live=false;}
  speed(rate,observer){this.set(this.snapshot(observer).utc,rate);}
  reset(){this.live=true;}
 }
 root.AstroSkyClock=SkyClock;root.skyVisualClock=new SkyClock();
 if(typeof module!=='undefined'&&module.exports)module.exports=SkyClock;
})(globalThis);

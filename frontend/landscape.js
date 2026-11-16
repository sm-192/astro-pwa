/* Bloqueio visual em retrato, sem solicitar orientação ou tela cheia. */
(function(root){
  'use strict';
  function isLandscape(width,height,type,touch){
    return width>height && !(touch && typeof type==='string' && type.startsWith('portrait'));
  }
  const api={isLandscape};
  if(typeof module!=='undefined' && module.exports)module.exports=api;
  root.AstroLandscape=api;
  if(!root.document)return;
  const doc=root.document,app=doc.querySelector('#app'),gate=doc.querySelector('#landscape-gate');
  let wasBlocked;
  function update(){
    const blocked=!isLandscape(root.innerWidth,root.innerHeight,root.screen?.orientation?.type,root.navigator.maxTouchPoints>0);
    doc.documentElement.classList.toggle('landscape-blocked',blocked);
    app.inert=blocked;app.setAttribute('aria-hidden',String(blocked));gate.setAttribute('aria-hidden',String(!blocked));
    if(blocked && !wasBlocked)gate.focus({preventScroll:true});
    wasBlocked=blocked;
  }
  root.addEventListener('resize',update);
  doc.addEventListener('fullscreenchange',update);
  doc.addEventListener('visibilitychange',update);
  root.screen?.orientation?.addEventListener?.('change',update);
  for(const name of ['click','pointerdown','keydown','submit','input','change']){
    app.addEventListener(name,event=>{
      if(doc.documentElement.classList.contains('landscape-blocked')){event.preventDefault();event.stopImmediatePropagation();}
    },true);
  }
  update();
})(globalThis);

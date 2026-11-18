/* Planejamento esférico, sem DOM ou controle de equipamentos. */
(function(root){
 'use strict';
 const R=Math.PI/180,normal=v=>{const n=Math.hypot(...v);return v.map(x=>x/n);},dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
 const coord=v=>({ra:((Math.atan2(v[1],v[0])/R/15)%24+24)%24,dec:Math.asin(Math.max(-1,Math.min(1,v[2])))/R});
 function basis(ra,dec){const a=ra*15*R,d=dec*R;return {forward:[Math.cos(a)*Math.cos(d),Math.sin(a)*Math.cos(d),Math.sin(d)],east:[-Math.sin(a),Math.cos(a),0],north:[-Math.cos(a)*Math.sin(d),-Math.sin(a)*Math.sin(d),Math.cos(d)]};}
 function transport(axis,from,to){const k=cross(from,to),c=dot(from,to),s=Math.hypot(...k);if(s<1e-12)return axis.slice();const u=k.map(x=>x/s),v=cross(u,axis),q=dot(u,axis);return axis.map((x,i)=>x*c+v[i]*s+u[i]*q*(1-c));}
 function deepFreeze(v){if(v&&typeof v==='object'){Object.values(v).forEach(deepFreeze);Object.freeze(v);}return v;}
 function createPlan(o){
  for(const key of ['ra','dec','rows','columns','overlap','angle','focal'])if(!Number.isFinite(o[key]))throw Error('Parâmetro de mosaico inválido: '+key);
  if(o.ra<0||o.ra>=24||Math.abs(o.dec)>90)throw Error('Centro do mosaico inválido.');
  if(!Number.isInteger(o.rows)||!Number.isInteger(o.columns)||o.rows<1||o.columns<1||o.rows>5||o.columns>5)throw Error('Use de 1 a 5 linhas e colunas, até 25 painéis.');
  if(o.overlap<0||o.overlap>50)throw Error('Sobreposição deve estar entre 0 e 50%.');
  if(o.angle<0||o.angle>=360||o.focal<8||o.focal>4000)throw Error('Rotação ou distância focal inválida.');
  const c=o.camera;if(!c||![c.sensorWidthMm,c.sensorHeightMm,c.width,c.height].every(x=>Number.isFinite(x)&&x>0))throw Error('Sensor inválido.');
  if(!['rows','snake'].includes(o.order))throw Error('Ordem de painéis inválida.');
  const tx=c.sensorWidthMm/(2*o.focal),ty=c.sensorHeightMm/(2*o.focal),step=1-o.overlap/100;
  const spanX=tx*(1+(o.columns-1)*step),spanY=ty*(1+(o.rows-1)*step);
  if(Math.atan(Math.hypot(spanX,spanY))/R>55)throw Error('Área muito ampla nesta versão. Reduza a grade ou aumente a distância focal.');
  const b=basis(o.ra,o.dec),a=o.angle*R;
  const xAxis=b.east.map((v,i)=>-v*Math.cos(a)-b.north[i]*Math.sin(a)),yAxis=b.east.map((v,i)=>v*Math.sin(a)-b.north[i]*Math.cos(a));
  const panels=[];
  for(let row=0;row<o.rows;row++)for(let n=0;n<o.columns;n++){
   const column=o.order==='snake'&&row%2?o.columns-1-n:n;
   const x=(column-(o.columns-1)/2)*2*tx*step,y=(row-(o.rows-1)/2)*2*ty*step;
   const direction=normal(b.forward.map((v,i)=>v+x*xAxis[i]+y*yAxis[i]));
   const xx=transport(xAxis,b.forward,direction),yy=transport(yAxis,b.forward,direction),center=coord(direction),local=basis(center.ra,center.dec);
   const angle=((Math.atan2(-dot(xx,local.north),-dot(xx,local.east))/R)%360+360)%360;
   const corners=[[-1,-1],[1,-1],[1,1],[-1,1]].map(([sx,sy])=>coord(normal(direction.map((v,i)=>v+sx*tx*xx[i]+sy*ty*yy[i]))));
   panels.push({index:panels.length+1,row:row+1,column:column+1,...center,angle,corners});
  }
  let maxX=0,maxY=0;
  for(const panel of panels)for(const corner of panel.corners){const v=basis(corner.ra,corner.dec).forward,z=dot(v,b.forward);if(z<=.01)throw Error('Área muito ampla para este planejamento.');maxX=Math.max(maxX,Math.abs(dot(v,b.east)/z));maxY=Math.max(maxY,Math.abs(dot(v,b.north)/z));}
  return deepFreeze({format:'astroberry-mosaic-plan',version:1,simulated:true,status:'draft',anchor:{ra:o.ra,dec:o.dec,label:String(o.label||'Centro da vista').slice(0,120)},targetId:o.targetId||null,profileId:o.profileId||null,profileName:String(o.profileName||'').slice(0,80),camera:{width:c.width,height:c.height,sensorWidthMm:c.sensorWidthMm,sensorHeightMm:c.sensorHeightMm},focal:o.focal,rows:o.rows,columns:o.columns,overlap:o.overlap,angle:o.angle,order:o.order,field:{width:2*Math.atan(tx)/R,height:2*Math.atan(ty)/R},extent:{width:2*Math.atan(maxX)/R,height:2*Math.atan(maxY)/R},panels});
 }
 const api=Object.freeze({createPlan});root.AstroMosaic=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);

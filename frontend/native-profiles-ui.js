/* Native Ekos profiles live on the Pi. Only an explicit confirmation writes. */
'use strict';
(function(){
 const messages={
  'profiles-changed':'Os perfis mudaram. Reabra o editor para carregar a versão atual.',
  'equipment-operation-active':'Encerre o vídeo, a fila de captura e os movimentos. Desabilite o controle da câmera antes de salvar.',
  'duplicate-profile':'Já existe um perfil com esse nome.',
  'profile-protected':'Este perfil contém equipamentos ou opções que o editor não suporta.',
  'last-profile':'Mantenha ao menos um perfil de conexão.',
  'invalid-profile':'Confira o nome, a câmera e os equipamentos selecionados.',
  'invalid-camera':'Escolha um driver de câmera instalado.',
  'profile-reload-failed':'O KStars não voltou a responder. Atualize o painel para conferir o salvamento.',
  'profile-stop-failed':'Não foi possível pausar o KStars com segurança.',
  'capture-train-unavailable':'Confira a câmera e o conjunto óptico da sessão atual.',
  'multi-train-driver':'Mantenha os drivers do perfil com vários conjuntos ou crie uma cópia.',
  'scheduler-not-idle':'O agendador do Ekos está ocupado.'
 };
 let saving=false;
 async function request(body,csrf){
  const url=new URL('bridge/session/'+(body?'profile':'profiles'),location.href);
  if(url.origin!==location.origin||!url.pathname.startsWith('/pwa/bridge/'))throw Error('Endereço inválido.');
  const response=await fetch(url,{method:body?'POST':'GET',cache:'no-store',credentials:'same-origin',
   signal:AbortSignal.timeout(body?105000:10000),headers:body?{'Content-Type':'application/json','X-Astroberry-CSRF':csrf}:{},
   body:body?JSON.stringify(body):undefined});
  const data=await response.json();
  if(!response.ok)throw Error(messages[data.error]||'Operação não confirmada. Confira a sessão do Ekos e recarregue os perfis.');
  return data;
 }
 function open(preferred){
  utility('Perfis do Ekos',`
   <section id="ep-editor">
    <p id="ep-message" role="status">Lendo perfis do Pi…</p>
    <fieldset id="ep-fields" disabled>
     <label>Perfil salvo no Pi<select id="ep-select"></select></label>
     <div class="ep-row"><button id="ep-new">Novo</button><button id="ep-copy">Duplicar conjunto</button></div>
     <form id="ep-form" hidden>
      <label>Nome do perfil<input id="ep-name" maxlength="80" required autocomplete="off"></label>
      <label id="ep-train-label">Conjunto principal<select id="ep-train"></select></label>
      <label>Óptica<select id="ep-scope"></select></label>
      <label>Driver da câmera<select id="ep-ccd"></select></label>
      <label id="ep-device">Câmera no INDI<input id="ep-camera" list="ep-devices" maxlength="96" autocomplete="off"></label>
      <datalist id="ep-devices"></datalist>
      <div class="ep-options">
       <label><input type="checkbox" id="ep-mount">OnStep</label>
       <label><input type="checkbox" id="ep-focus">Foco · E0</label>
       <label><input type="checkbox" id="ep-rotator">Rotador · Z</label>
       <label><input type="checkbox" id="ep-gps">GPSD</label>
       <label><input type="checkbox" id="ep-sky">SkySafari</label>
      </div>
      <p class="hint" id="ep-note"></p>
      <button type="submit" class="green" id="ep-save">Salvar perfil</button>
      <button type="button" id="ep-delete">Excluir perfil</button>
     </form>
    </fieldset>
    <button id="ep-back">Voltar à conexão</button>
    <dialog id="ep-dialog"><h3 id="ep-title"></h3><p id="ep-warning"></p>
     <p>O KStars será fechado e reaberto. Será preciso iniciar o perfil novamente. O servidor INDI continuará ligado.</p>
     <div class="ep-row"><button id="ep-cancel">Cancelar</button><button id="ep-confirm" class="green">Confirmar</button></div>
    </dialog>
   </section>`,()=>{init(preferred);});
 }
 async function init(preferred){
  const root=$('#ep-editor'),el=id=>root.querySelector('#ep-'+id);
  const msg=text=>{el('message').textContent=text;};
  const options=(id,values)=>el(id).replaceChildren(...values.map(([key,label])=>new Option(label,key)));
  el('back').onclick=()=>ekosSessionUI.open();
  if(saving){msg('Aguardando a atualização do KStars…');return;}
  let catalog;
  try{catalog=await request();}catch(e){msg(e.message);return;}
  if(!root.isConnected)return;
  const profiles=catalog.items.filter(p=>p.editable),links=['focus','rotator','gps','sky'];
  let current=null,dirty=false,operation;
  options('select',profiles.map(p=>[p.id,p.name+(p.editable?'':' · protegido')]));
  options('scope',[['--','Sem óptica'],...catalog.scopes.map(s=>[s,s])]);
  options('ccd',[['','Sem câmera'],...catalog.ccds.map(s=>[s,s])]);
  const cameras=new Set(profiles.flatMap(p=>p.trains?.map(t=>t.camera)||[]));
  if(cameraControl.data?.ready)cameras.add(cameraControl.data.camera);
  options('devices',[...cameras].filter(Boolean).map(n=>[n,n]));
  function sync(){
   for(const k of links){
    el(k).disabled=!el('mount').checked;
    if(el(k).disabled)el(k).checked=false;
   }
   el('device').hidden=!el('ccd').value;
   el('camera').required=!!el('ccd').value;
   el('save').disabled=!el('mount').checked&&!el('ccd').value;
  }
  function fill(t){
   el('scope').value=t?.scope||'--';
   el('camera').value=t?.camera||'';
   el('focus').checked=!!t?.focus;el('rotator').checked=!!t?.rotator;
   sync();
  }
  function load(p,copy=false){
   const fromCopy=copy?el('train').value:null;
   current=copy?null:p;dirty=false;
   el('select').value=current?.id||'';
   el('copy').disabled=!current?.editable;
   el('delete').hidden=!current;
   el('form').hidden=!!p&&!p.editable;
   if(el('form').hidden){msg('Perfil protegido. Crie um novo perfil para usar os equipamentos locais.');return;}
   msg(copy?'Cópia do conjunto selecionado.':p?'':'Novo perfil');
   el('name').value=copy?p.name.slice(0,70)+' · cópia':p?.name||'';
   const trains=current?.trains||[];
   options('train',trains.map(t=>[t.id,t.name]));
   el('train-label').hidden=!trains.length;
   if(trains.some(t=>t.id===p.primary))el('train').value=p.primary;
   el('ccd').value=p?.ccd||'';
   el('mount').checked=!!p?.mount;
   el('mount').disabled=el('ccd').disabled=trains.length>1;
   el('gps').checked=!!p?.gps;el('sky').checked=!!p?.sky;
   el('note').textContent=(trains.length>1?'O conjunto escolhido será o principal. Os outros serão preservados. ':'')+
    'Usa o servidor INDI do Pi, com conexão automática desligada.';
   fill(p?.trains.find(t=>String(t.id)===(copy?fromCopy:el('train').value)));
  }
  const discard=()=>!dirty||confirm('Descartar alterações ainda não salvas?');
  el('form').oninput=()=>{dirty=true;};
  el('select').onchange=()=>{if(discard())load(profiles.find(p=>p.id===Number(el('select').value)));else el('select').value=current?.id||'';};
  el('train').onchange=()=>{fill(current.trains.find(t=>t.id===Number(el('train').value)));dirty=true;};
  el('mount').onchange=sync;
  el('ccd').onchange=()=>{
   const p=profiles.find(p=>p.editable&&p.ccd===el('ccd').value&&p.trains.some(t=>t.camera));
   el('camera').value=p?.trains.find(t=>t.camera)?.camera||'';sync();
  };
  el('new').onclick=()=>{if(discard()){load(null);el('name').focus();}};
  el('copy').onclick=()=>{if(discard()){load(current,true);el('name').select();}};
  function prompt(op){
   operation=op;
   el('title').textContent=(op==='delete'?'Excluir “'+current.name+'”': 'Salvar “'+el('name').value.trim()+'”')+'?';
   el('warning').textContent=op==='delete'?'O perfil e todos os seus conjuntos ópticos serão removidos. As capturas serão preservadas.':
    (current&&!current.shared?'O perfil passará a usar o servidor INDI existente no Pi. ':'')+'O Pi salvará um backup antes da alteração.';
   el('confirm').textContent=op==='delete'?'Excluir e reiniciar KStars':'Salvar e reiniciar KStars';
   el('dialog').showModal();el('cancel').focus();
  }
  el('form').onsubmit=e=>{e.preventDefault();prompt(current?'edit':'create');};
  el('delete').onclick=()=>prompt('delete');
  el('cancel').onclick=()=>el('dialog').close();
  el('confirm').onclick=async()=>{
   if(saving)return;
   el('dialog').close();
   const body={operation,id:current?.id||0,revision:catalog.revision,confirmRestart:true,
    requestId:Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('')};
   if(operation==='delete')body.name=current.name;
   else body.profile={name:el('name').value.trim(),train:Number(el('train').value),scope:el('scope').value,
    ccd:el('ccd').value,camera:el('ccd').value?el('camera').value.trim():'',
    ...Object.fromEntries(['mount',...links].map(k=>[k,el(k).checked]))};
   saving=true;el('fields').disabled=true;el('back').disabled=true;
   msg('Verificando equipamentos e atualizando os perfis…');el('message').scrollIntoView({block:'nearest'});
   try{
    const result=await request(body,catalog.csrf);
    if(root.isConnected&&!$('#utility-panel').hidden)ekosSessionUI.open(result.deleted?undefined:result.name);
    toast(result.loaded?(result.deleted?'Perfil excluído.':'Perfil salvo no Pi.'):'Gravado. Confira o carregamento do KStars.');
   }catch(e){msg(e.message);el('fields').disabled=false;el('back').disabled=false;el('message').scrollIntoView({block:'nearest'});}
   finally{saving=false;}
  };
  el('fields').disabled=false;
  load(profiles.find(p=>p.name===preferred)||profiles.find(p=>p.editable)||null);
 }
 async function prepare(name){
  if(saving)return;
  if(!confirm('Reabrir o KStars para trocar de perfil? O INDI continuará ligado. Depois, inicie o perfil escolhido.'))return;
  saving=true;
  try{
   const catalog=await request(),target=catalog.items.find(p=>p.name===name&&p.editable&&p.shared&&!p.auto);
   if(!target)throw Error('Confira o perfil selecionado.');
   const result=await request({operation:'select',id:target.id,name,revision:catalog.revision,confirmRestart:true,
    requestId:Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('')},catalog.csrf);
   if(result.loaded)ekosSessionUI.open(name);
   toast(result.loaded?'Perfil selecionado. Toque em Iniciar.':'Aguarde o KStars e confira a conexão.');
  }catch(e){toast(e.message);}
  finally{saving=false;}
 }
 globalThis.nativeProfilesUI={open,prepare};
})();

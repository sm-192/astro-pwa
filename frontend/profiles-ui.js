/* Editor de perfis no navegador. Não cria perfis INDI/Ekos. */
'use strict';
let profileStorage;
try { profileStorage = window.localStorage; } catch { profileStorage = null; }
const profiles = new AstroProfiles.ProfileStore(profileStorage);
const profileRotations = new Map();
let activeProfile;
function applyProfile(profile) {
  if(typeof planningState!=='undefined'&&planningState.mode)throw Error('Confirme ou cancele o posicionamento primeiro.');
  if(bridge.sequence.active||(typeof targetSession!=='undefined'&&targetSession.pending))throw Error('Conclua ou cancele a sequência planejada antes de trocar de perfil.');
  if (rotation.pending || state.drag) throw new Error('Conclua o gesto ou a rotação planejada antes de trocar de perfil.');
  if (activeProfile) profileRotations.set(activeProfile.id, rotation);
  activeProfile = profile;
  rotation = profileRotations.get(profile.id) || new F.RotationModel();
  bridge.rotatorAngle = rotation.reportedAngle;
  state.camera = profile.camera; state.focal = profile.focalLength;
  $('#focal-length').value = profile.focalLength;
  $('#fov-caption').textContent = 'CAMPO · ' + state.focal.toLocaleString('pt-BR') + ' mm';
  $('#frame-ratio').textContent = (profile.camera.width / profile.camera.height).toLocaleString('pt-BR', { maximumFractionDigits: 3 }) + ':1';
  $('#sensor-note').textContent = 'Retângulo ilustrativo: imagem sem calibração astrométrica. Sensor do perfil: ' + profile.camera.sensorWidthMm.toLocaleString('pt-BR') + ' × ' + profile.camera.sensorHeightMm.toLocaleString('pt-BR') + ' mm.';
  $('#camera-button').title = 'Câmera do perfil planejado: ' + profile.camera.model;
  $('#mount-button span').textContent = profile.mount || 'Montagem';
  $('#mount-button').title = 'Montagem do perfil planejado: ' + (profile.mount || 'não configurada');
  $('#mount-profile-name').textContent = profile.mount || 'Sem montagem';
  $('#connection-button').title = 'Perfil planejado ativo: ' + profile.name;
  $('#rotation-status').textContent = 'Perfil planejado: ' + profile.name + '. Nenhum comando físico enviado.';
  refreshRotation(); positionImage();
  if(typeof planetariumState!=='undefined'&&planetariumState.active)requestSkyDraw();
}
function openCamera() { openCapturePanel(); }

function openProfiles() { openProfileEditor(null); }
function openObservedProfile(draft) { openProfileEditor(draft); }
function openProfileEditor(draft = null) {
  const markup = '' +
    '<p class="hint">Perfis de enquadramento salvos neste navegador. Para conectar equipamentos, use Conexão.</p>'+
    '<label>Perfis salvos<select id="profile-select" aria-label="Selecionar perfil salvo"></select></label>' +
    '<div class="profile-buttons"><button id="profile-use" type="button">Usar selecionado</button><button id="profile-new" type="button">Novo perfil</button></div>' +
    '<button id="profile-copy" type="button">Duplicar perfil selecionado</button>'+
    '<details><summary>Importar ou exportar</summary><div class="profile-buttons"><button id="profile-export" type="button">Exportar JSON</button><button id="profile-import" type="button">Importar JSON</button></div>' +
    '<input id="profile-file" type="file" accept=".json,application/json" hidden aria-label="Arquivo de perfis para importar">' +
    '<p class="hint">A importação adiciona cópias sem trocar o perfil ativo.</p></details>' +
    '<form id="profile-form"><label>Nome do perfil<input id="profile-name" required maxlength="80" autocomplete="off"></label>' +
    '<fieldset><legend>Câmera</legend><label>Tipo<select id="profile-type"><option value="dslr">DSLR / mirrorless</option><option value="dedicated">Câmera dedicada</option></select></label>' +
    '<label>Modelo<input id="profile-camera" required maxlength="80" autocomplete="off"></label>' +
    '<div class="profile-grid"><label>Largura · px<input id="profile-width" type="number" min="1" max="50000" step="1" required></label><label>Altura · px<input id="profile-height" type="number" min="1" max="50000" step="1" required></label>' +
    '<label>Sensor · largura mm<input id="profile-sensor-width" type="number" min="0.1" max="100" step="any" required></label><label>Sensor · altura mm<input id="profile-sensor-height" type="number" min="0.1" max="100" step="any" required></label></div>' +
    '<p class="hint">Preencha as dimensões conforme a ficha técnica. Não há detecção automática.</p></fieldset>' +
    '<fieldset><legend>Óptica e equipamentos</legend><label>Distância focal · mm<input id="profile-focal" type="number" min="8" max="4000" step="any" required></label>' +
    '<label>Montagem<input id="profile-mount" maxlength="80" placeholder="Não configurada"></label>' +
    '<label>Conexão da montagem<select id="profile-mount-transport"><option value="unspecified">Não definida</option><option value="bluetooth">Bluetooth</option><option value="usb">USB / serial</option><option value="network">Rede</option></select></label>' +
    '<label id="profile-bluetooth-label">Tipo de Bluetooth<select id="profile-bluetooth-mode"><option value="unconfirmed">A confirmar no equipamento</option><option value="classic-serial">Clássico / serial</option><option value="ble">BLE</option></select></label>' +
    '<p class="hint">O pareamento é feito no painel Bluetooth.</p>' +
    '<label>Foco<input id="profile-focus" maxlength="80" placeholder="Manual / não configurado"></label>' +
    '<label>Rotador<input id="profile-rotator" maxlength="80" placeholder="Não configurado"></label></fieldset>' +
    '<button class="green" type="submit">Salvar e usar perfil</button><button id="profile-cancel" type="button">Descartar edição</button></form>' +
    '<p id="profile-status" class="profile-status" role="status"></p>';
  utility('Equipamentos', markup, () => {
    $('#utility-panel').classList.add('profile-editor');
    const select = $('#profile-select'), form = $('#profile-form');
    let editingId, dirty = false;
    function list() {
      select.replaceChildren();
      for (const record of profiles.list()) {
        const option = document.createElement('option'); option.value = record.id;
        option.textContent = record.name + (record.id === profiles.activeId ? ' · ativo' : ''); select.append(option);
      }
    }
    function fill(profile) {
      editingId = profile.id;
      const values = { name: profile.name, type: profile.camera.type, camera: profile.camera.model, width: profile.camera.width, height: profile.camera.height,
        'sensor-width': profile.camera.sensorWidthMm, 'sensor-height': profile.camera.sensorHeightMm, focal: profile.focalLength, mount: profile.mount, focus: profile.focus, rotator: profile.rotator,
        'mount-transport': profile.mountConnection?.transport || 'unspecified', 'bluetooth-mode': profile.mountConnection?.bluetoothMode || 'unconfirmed' };
      for (const [key, value] of Object.entries(values)) $('#profile-' + key).value = value;
      bluetoothVisibility();
      dirty = false;
    }
    function status(message) { $('#profile-status').textContent = message; }
    function mayDiscard() { return !dirty || window.confirm('Descartar as alterações ainda não salvas deste perfil?'); }
    function selected() { return profiles.list().find(record => record.id === select.value); }
    function bluetoothVisibility(){const show=$('#profile-mount-transport').value==='bluetooth';$('#profile-bluetooth-label').hidden=!show;$('#profile-bluetooth-mode').disabled=!show;}
    $('#profile-mount-transport').addEventListener('change',bluetoothVisibility);
    $('#profile-export').addEventListener('click', () => {
      let url;
      try {
        const blob = new Blob([profiles.exportBundle()], { type: 'application/json;charset=utf-8' });
        url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        const today = new Date();
        const date = [today.getFullYear(), String(today.getMonth() + 1).padStart(2, '0'), String(today.getDate()).padStart(2, '0')].join('-');
        link.href = url; link.download = 'astroberry-perfis-' + date + '.json';
        document.body.append(link); link.click(); link.remove();
        status('Download do JSON solicitado. Confira Downloads no navegador. Alterações ainda não salvas no formulário não foram incluídas.');
      } catch { status('Não foi possível gerar o arquivo de perfis neste navegador.'); }
      finally { if (url) setTimeout(() => URL.revokeObjectURL(url), 1500); }
    });
    $('#profile-import').addEventListener('click', () => $('#profile-file').click());
    $('#profile-file').addEventListener('change', async event => {
      const input = event.currentTarget, file = input.files?.[0];
      if (!file) return;
      const importButton = $('#profile-import');
      importButton.disabled = true;
      try {
        if (file.size > AstroProfiles.MAX_IMPORT_BYTES) throw Error('O arquivo deve ter no máximo 256 KB.');
        const source = await file.text();
        // Não aplicar uma leitura concluída depois de o usuário fechar ou trocar de painel.
        if ($('#profile-form') !== form || $('#utility-panel').hidden) return;
        if (rotation.pending || state.drag) throw Error('Aguarde a rotação planejada terminar antes de importar.');
        const records = AstroProfiles.readBundle(source);
        if (profiles.list().length + records.length > 50) throw Error('A importação ultrapassaria o limite de 50 perfis.');
        if (!window.confirm('Adicionar ' + records.length + ' perfil(is) como cópias? Os perfis existentes, o perfil ativo e a edição atual serão preservados.')) { status('Importação cancelada. Nenhum perfil alterado.'); return; }
        const selectedId = select.value;
        const result = profiles.importBundle(source);
        list(); select.value = selectedId;
        status(result.count + ' perfil(is) adicionado(s). Perfil ativo e edição preservados. ' + (profiles.warning || 'Salvos neste navegador.'));
        toast(result.persisted ? 'Perfis importados como cópias, sem trocar o perfil ativo.' : 'Perfis importados somente nesta sessão. Exporte um JSON para preservá-los.');
      } catch (error) {
        if ($('#profile-form') === form) status(error.message);
      } finally { input.value = ''; importButton.disabled = false; }
    });
    list(); select.value = profiles.activeId; fill(profiles.active());
    if(draft){fill(draft);select.value='';dirty=true;status('Rascunho da leitura Ekos: revise tipo de câmera, óptica e equipamentos. Nada foi salvo ou aplicado.');}
    else status(profiles.warning || 'Perfil ativo: ' + profiles.active().name + '. Dados apenas neste navegador.');
    form.addEventListener('input', () => { dirty = true; });
    form.addEventListener('change', () => { dirty = true; });
    select.addEventListener('change', () => {
      if (!mayDiscard()) { select.value = editingId || profiles.activeId; return; }
      fill(selected()); status('Editando perfil salvo. Use ou salve para ativar.');
    });
    $('#profile-copy').addEventListener('click', () => {
      const original=selected();
      if(!original){status('Selecione um perfil salvo para duplicar.');return;}
      if(!mayDiscard())return;
      fill({...original,id:'',name:original.name.slice(0,72)+' · cópia'});
      select.value='';dirty=true;status('Dê um nome à cópia e ajuste a distância focal.');
      $('#profile-name').focus();$('#profile-name').select();
    });
    $('#profile-new').addEventListener('click', () => {
      if (!mayDiscard()) return;
      const draft = profiles.active(); draft.id = ''; draft.name = ''; draft.camera.model = '';
      fill(draft); select.value = ''; dirty = true;
      status('Novo perfil. Dimensões iniciais copiadas do ativo; ajuste para o seu equipamento.'); $('#profile-name').focus();
    });
    $('#profile-cancel').addEventListener('click', () => { list(); select.value = profiles.activeId; fill(profiles.active()); status('Edição descartada. Perfil ativo preservado.'); });
    $('#profile-use').addEventListener('click', () => {
      if (!select.value) { status('Salve o novo perfil antes de usá-lo.'); return; }
      if (!mayDiscard()) return;
      try {
        if (rotation.pending || state.drag) throw Error('Aguarde a rotação planejada terminar.');
        if(bridge.sequence.active||(typeof targetSession!=='undefined'&&targetSession.pending))throw Error('Conclua ou cancele a sequência antes de trocar de perfil.');
        const profile = profiles.select(select.value); applyProfile(profile); list(); select.value = profile.id; fill(profile);
        status(profiles.warning || 'Perfil planejado ativo: ' + profile.name); toast('Perfil planejado selecionado. Nenhum equipamento conectado.');
      } catch (error) { status(error.message); }
    });
    form.addEventListener('submit', event => {
      event.preventDefault(); if (!form.reportValidity()) return;
      try {
        if (rotation.pending || state.drag) throw Error('Aguarde a rotação planejada terminar.');
        const value = key => $('#profile-' + key).value;
        const num = key => $('#profile-' + key).valueAsNumber;
        const profile = { id: editingId || 'profile-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 8), name: value('name'),
          camera: { type: value('type'), model: value('camera'), width: num('width'), height: num('height'), sensorWidthMm: num('sensor-width'), sensorHeightMm: num('sensor-height') },
          focalLength: num('focal'), mount: value('mount'), focus: value('focus'), rotator: value('rotator'),
          mountConnection: { transport: value('mount-transport'), bluetoothMode: value('bluetooth-mode') } };
        if(bridge.sequence.active||(typeof targetSession!=='undefined'&&targetSession.pending))throw Error('Conclua ou cancele a sequência antes de salvar outro perfil ativo.');
        const saved = profiles.save(profile); applyProfile(saved); list(); select.value = saved.id; fill(saved);
        status(profiles.warning || 'Salvo neste navegador e aplicado à planejamento.'); toast(profiles.persisted ? 'Perfil salvo neste navegador.' : 'Perfil aplicado somente nesta sessão; armazenamento indisponível.');
      } catch (error) { status(error.message); }
    });
  });
}
applyProfile(profiles.active());
if (profiles.warning) toast(profiles.warning);

/* Astroberry PWA v2. MockBridge exclusivamente local; nenhum acesso a equipamentos. */
'use strict';
const $ = selector => document.querySelector(selector);
const F = globalThis.AstroFraming;
class MockBridge {
  constructor() {
    this.simulated = true;
    this.battery = new AstroPower.MockBattery();
    this.sequence = new AstroCapture.MockCaptureSequence();
    this.captureCount = 0;
    this.rotatorAngle = 0;
  }
  getBatteryState() { return this.battery.snapshot(); }
  subscribeBattery(listener) { return this.battery.subscribe(listener); }
  setBatteryDemo(percent,charging) { this.battery.setDemo(percent,charging); }
  async rotateTo(angle) {
    await new Promise(resolve => setTimeout(resolve, 650));
    this.rotatorAngle = F.rotationAngle(angle);
    return { simulated: true, angle: this.rotatorAngle };
  }
  async gotoTarget(target) {
    await new Promise(resolve=>setTimeout(resolve,500));
    return {simulated:true,id:target.id,ra:target.ra,dec:target.dec};
  }
  capture() { return { simulated: true, number: ++this.captureCount }; }
}
const bridge = new MockBridge();
let rotation = new F.RotationModel(bridge.rotatorAngle);
const state = { target:null, camera: F.CAMERA, focal: 50, iso: 800, exposure: 2, quantity: 5, mode: 'Única', format:'FITS', frameType:'LIGHT', framing: false, drag: null, toastTimer: null };
const degrees = n => n.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '°';
const rotationDegrees = n => n.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1, signDisplay: 'exceptZero' }) + '°';
function toast(message, context = 'SIMULAÇÃO') {
  $('#toast').textContent = context + ' · ' + message;
  $('#toast').hidden = false;
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => { $('#toast').hidden = true; }, 3600);
}
function setExpanded(button, expanded) {
  $(button).setAttribute('aria-expanded', String(expanded));
  $(button).classList.toggle('selected', expanded);
}
function hideMount() {
  $('#mount-panel').hidden = true;
  $('#mount-peek').hidden = false;
  setExpanded('#mount-button', false);
}
function toggleMount() {
  const show = $('#mount-panel').hidden;
  if (show) { closeFraming(); $('#utility-panel').hidden = true; }
  $('#mount-panel').hidden = !show;
  $('#mount-peek').hidden = show;
  setExpanded('#mount-button', show);
}
function openFraming(editField = false) {
  if(typeof planningState!=='undefined'&&planningState.mode)finishPlanning(false);
  if(typeof stopSkySensors==='function')stopSkySensors('Pausado para editar o campo.');
  if(typeof mosaicState!=='undefined'&&mosaicState.visible){mosaicState.visible=false;mosaicVisibility();}
  hideMount(); $('#utility-panel').hidden = true;
  state.framing = true;
  $('#stage').classList.add('framing-active', 'framing-editing');
  $('#stage').classList.toggle('field-gesture',editField === true);
  $('#field-gesture-toggle')?.setAttribute('aria-pressed',String(editField === true));
  $('#fov-frame').hidden = false;
  $('#framing-panel').hidden = false;
  setExpanded('#framing-button', true);
  setExpanded('#rotator-button', true);
  positionImage();
  refreshRotation();
}
function closeFraming() {
  if (gesture.points.size) endGesture(true);
  $('#framing-panel').hidden = true;
  $('#stage').classList.remove('framing-editing','field-gesture');
  setExpanded('#framing-button', false);
  setExpanded('#rotator-button', false);
  // O campo permanece visível após recolher o painel.
}
function setFrameVisible(visible) {
  if (visible) openFraming();
  else {
    closeFraming(); $('#fov-frame').hidden = true;
    state.framing = false; $('#stage').classList.remove('framing-active'); positionImage();
  }
}
function displayFieldAngle(){return rotation.desiredAngle;}
function refreshRotation() {
  const value = rotation.desiredAngle;
  $('#fov-caption').textContent = 'CAMPO · ' + state.focal.toLocaleString('pt-BR') + ' mm';
  $('#fov-frame').style.setProperty('--angle', displayFieldAngle() + 'deg');
  $('#fov-frame').setAttribute('aria-valuenow', value.toFixed(1));
  $('#fov-frame').setAttribute('aria-valuetext', rotationDegrees(value) + ' desejado, ' + rotationDegrees(rotation.reportedAngle) + ' informado simulado');
  $('#fov-angle').textContent = rotationDegrees(value);
  $('#desired-readout').textContent = rotationDegrees(value);
  $('#reported-readout').textContent = rotationDegrees(rotation.reportedAngle);
  // Não sobrescrever o campo enquanto o usuário estiver digitando.
  if (document.activeElement !== $('#angle-input')) $('#angle-input').value = value.toFixed(1);
  $('#fov-frame').classList.toggle('busy', rotation.pending);
  const busy = rotation.pending || Boolean(state.drag);
  ['#rotation-confirm', '#rotation-cancel', '#angle-input', '#angle-minus', '#angle-plus', '#focal-length'].forEach(id => { $(id).disabled = busy; });
  document.querySelectorAll('[data-rotation-preset]').forEach(button => { button.disabled = busy; });
  $('#angle-minus').disabled = busy || value <= F.ROTATION_MIN;
  $('#angle-plus').disabled = busy || value >= F.ROTATION_MAX;
  $('#rotation-confirm').textContent = rotation.pending ? 'Simulando rotação…' : 'Confirmar rotação';
  if(typeof positionSessionCounter==='function')positionSessionCounter();
  $('#field-readout').textContent = degrees(F.fieldOfView(state.focal, state.camera).width) + ' × ' + degrees(F.fieldOfView(state.focal, state.camera).height);
}
function desired(angle) {
  try {
    rotation.setDesired(angle);
    $('#rotation-status').textContent = 'Ajuste pendente. Nenhum comando enviado.';
    refreshRotation();
  } catch (error) { toast(error.message); }
}
function positionImage() {
  const stage = $('#stage'), image = $('#sky');
  const inSky = typeof planetariumState !== 'undefined' && planetariumState.active;
  const rect = inSky ? {x:0,y:0,width:stage.clientWidth,height:stage.clientHeight} : F.containedRect(stage.clientWidth, stage.clientHeight, image.naturalWidth, image.naturalHeight);
  const plane = $('#image-plane');
  Object.assign(plane.style, { left: rect.x + 'px', top: rect.y + 'px', width: rect.width + 'px', height: rect.height + 'px' });
  const size = inSky ? planetariumFrameSize() : F.overlaySize(rect.width, rect.height, state.focal, state.camera);
  $('#fov-frame').style.setProperty('--angle',displayFieldAngle()+'deg');
  Object.assign($('#fov-frame').style, { width: size.width + 'px', height: size.height + 'px' });
  if(typeof positionPlannedField==='function')positionPlannedField();
  if(typeof positionSessionCounter==='function')positionSessionCounter();
}
const gesture = new F.TwoFingerRotation();
function startGesture(event) {
  if (rotation.pending || $('#fov-frame').hidden || event.pointerType !== 'touch') return;
  if (!gesture.pointerDown(event.pointerId, event.clientX, event.clientY, rotation.desiredAngle)) return;
  event.preventDefault();
  $('#image-plane').setPointerCapture(event.pointerId);
  state.drag = gesture.active ? { initial: gesture.initialAngle } : null;
  $('#fov-frame').classList.toggle('dragging', gesture.active);
  refreshRotation();
}
function moveGesture(event) {
  if (!gesture.points.has(event.pointerId)) return;
  event.preventDefault();
  const angle = gesture.pointerMove(event.pointerId, event.clientX, event.clientY);
  state.drag = gesture.active ? { initial: gesture.initialAngle } : null;
  $('#fov-frame').classList.toggle('dragging', gesture.active);
  if (angle !== null) desired(angle);
  else refreshRotation();
}
function endGesture(cancelled) {
  const initial = state.drag?.initial;
  const pointers = [...gesture.points.keys()];
  gesture.reset(); state.drag = null;
  const plane = $('#image-plane');
  for (const id of pointers) if (plane.hasPointerCapture(id)) plane.releasePointerCapture(id);
  $('#fov-frame').classList.remove('dragging');
  if (cancelled && initial !== undefined && !rotation.pending) rotation.setDesired(initial);
  refreshRotation();
  $('#angle-input').value = rotation.desiredAngle.toFixed(1);
}
$('#image-plane').addEventListener('pointerdown', startGesture);
$('#image-plane').addEventListener('pointermove', moveGesture);
$('#image-plane').addEventListener('pointerup', event => {
  if (!gesture.points.has(event.pointerId)) return;
  gesture.pointerUp(event.pointerId); state.drag = null;
  if ($('#image-plane').hasPointerCapture(event.pointerId)) $('#image-plane').releasePointerCapture(event.pointerId);
  $('#fov-frame').classList.remove('dragging'); refreshRotation();
  $('#angle-input').value = rotation.desiredAngle.toFixed(1);
});
$('#image-plane').addEventListener('pointercancel', event => { if (gesture.points.has(event.pointerId)) endGesture(true); });
$('#image-plane').addEventListener('lostpointercapture', event => { if (gesture.points.has(event.pointerId)) endGesture(true); });
$('#fov-frame').addEventListener('keydown', event => {
  if (rotation.pending || state.drag) return;
  const direction = ['ArrowRight', 'ArrowUp'].includes(event.key) ? 1 : ['ArrowLeft', 'ArrowDown'].includes(event.key) ? -1 : 0;
  if (direction) { event.preventDefault(); desired(rotation.desiredAngle + direction * (event.shiftKey ? 1 : .1)); }
});
$('#angle-input').addEventListener('input', event => {
  if (event.target.value === '' || !event.target.validity.valid) return;
  desired(event.target.valueAsNumber);
});
$('#angle-input').addEventListener('change', event => {
  if (event.target.value === '' || !event.target.validity.valid) {
    event.target.value = rotation.desiredAngle.toFixed(1);
    toast('Use um ângulo entre −90° e +90°.');
  }
});
$('#angle-minus').addEventListener('click', () => desired(rotation.desiredAngle - .1));
$('#angle-plus').addEventListener('click', () => desired(rotation.desiredAngle + .1));
document.querySelectorAll('[data-rotation-preset]').forEach(button => button.addEventListener('click', () => desired(Number(button.dataset.rotationPreset))));
$('#focal-length').addEventListener('change', event => {
  try {
    F.fieldOfView(event.target.value, state.camera);
    state.focal = Number(event.target.value); refreshRotation(); positionImage();
  } catch (error) { event.target.value = state.focal; toast(error.message); }
});
$('#rotation-confirm').addEventListener('click', async () => {
  if (state.drag || rotation.pending) return;
  const task = rotation.confirm(bridge);
  refreshRotation();
  $('#rotation-status').textContent = 'Movimento fictício em andamento. Sem motor conectado.';
  try {
    await task;
    $('#rotation-status').textContent = 'Ângulo informado atualizado apenas na simulação.';
    toast('Rotação fictícia confirmada em ' + degrees(rotation.reportedAngle) + '.');
  } catch (error) { $('#rotation-status').textContent = error.message; }
  finally { refreshRotation(); }
});
$('#rotation-cancel').addEventListener('click', () => {
  rotation.cancel(); refreshRotation();
  $('#angle-input').value = rotation.desiredAngle.toFixed(1);
  $('#rotation-status').textContent = 'Ajuste cancelado. Ângulo simulado anterior preservado.';
});
$('#framing-button').addEventListener('click', () => {
  if ($('#framing-panel').hidden) openFraming(); else setFrameVisible(false);
});
$('#rotator-button').addEventListener('click', () => { if ($('#framing-panel').hidden) openFraming(); else closeFraming(); });
$('#framing-close').addEventListener('click', closeFraming);
$('#mount-button').addEventListener('click', toggleMount);
$('#mount-peek').addEventListener('click', toggleMount);
$('#mount-close').addEventListener('click', hideMount);
$('#target-form').addEventListener('submit', event => {
  event.preventDefault(); simulateMountGoto($('#target').value.trim());
});
document.querySelectorAll('[data-direction]').forEach(button => button.addEventListener('click', () => {
  toast('Direção ' + button.dataset.direction + ' · ' + $('#mount-speed').value + '×. Sem movimento real.');
}));
$('#mount-speed').addEventListener('input', event => { $('#speed-value').textContent = event.target.value + '×'; });
function histogramToggle(show) { $('#histogram').hidden = !show; setExpanded('#histogram-button', show); }
$('#histogram-button').addEventListener('click', () => histogramToggle($('#histogram').hidden));
$('#hist-close').addEventListener('click', () => histogramToggle(false));
$('#hist-auto').addEventListener('click', () => {
  const auto = $('#hist-auto').getAttribute('aria-pressed') !== 'true';
  $('#hist-auto').setAttribute('aria-pressed', String(auto)); $('#hist-auto').classList.toggle('green', auto);
  toast('Auto-stretch apenas ilustrativo. A imagem não foi processada.');
});
$('#hist-reset').addEventListener('click', () => {
  $('#hist-auto').setAttribute('aria-pressed', 'true'); $('#hist-auto').classList.add('green');
  toast('Histograma ilustrativo restaurado.');
});
$('#reticle-button').addEventListener('click', () => {
  $('#reticle').hidden = !$('#reticle').hidden;
  $('#reticle-button').setAttribute('aria-pressed', String(!$('#reticle').hidden));
  $('#reticle-button').classList.toggle('selected', !$('#reticle').hidden);
});
$('#coordinates-button').addEventListener('click', () => {
  $('#coordinates').hidden = !$('#coordinates').hidden; setExpanded('#coordinates-button', !$('#coordinates').hidden);
});
function utility(title, markup, callback) {
  closeFraming(); hideMount();
  $('#utility-panel').classList.remove('profile-editor','capture-panel','atlas-panel','mosaic-panel','files-panel');
  $('#utility-title').textContent = title; $('#utility-body').innerHTML = markup;
  $('#utility-panel').hidden = false;
  callback?.();
}
$('#utility-close').addEventListener('click', () => { $('#utility-panel').hidden = true; setExpanded('#options-button', false); });
$('#connection-button').addEventListener('click', () => openEkosStatus());
$('#camera-button').addEventListener('click', () => openCamera());
$('#focus-button').addEventListener('click', () => utility('Foco · demonstração', '<p>HFR indisponível. Assistente de foco real ainda não implementado.</p><label>Ajuste fictício<input type="range" min="0" max="100" value="50"></label><small>Nenhum motor acionado.</small>'));
$('#atlas-button').addEventListener('click',()=>showPlanetarium());
$('#solve-button').addEventListener('click', () => utility('Plate Solve', '<p>Reconhecimento astrométrico ainda não implementado.</p><p>O retângulo de campo não está calibrado nesta imagem.</p><small>Nenhum solver ou script executado.</small>'));
function options() {
  utility('Ajustes', '<p>Astroberry PWA v2 · somente simulação.</p><button id="option-profiles">Equipamentos</button><button id="option-fullscreen">Alternar tela cheia</button><button id="option-fit">Ajustar imagem à tela</button><button id="option-frame">Abrir enquadramento</button><button id="option-hide-frame">Ocultar campo de visão</button><small>Sem instalação de PWA ou service worker.</small>', () => {
    $('#option-profiles').addEventListener('click', openProfiles);
    $('#option-fullscreen').addEventListener('click', fullscreen);
    $('#option-fit').addEventListener('click', () => { positionImage(); toast('Imagem integral, sem recorte ou deformação.'); });
    $('#option-frame').addEventListener('click', openFraming);
    $('#option-hide-frame').addEventListener('click', () => { setFrameVisible(false); toast('Campo de visão oculto.'); });
  });
}
$('#options-button').addEventListener('click', options); $('#settings-button').addEventListener('click', options);
$('#iso-button').addEventListener('click', () => {
  if(globalThis.cameraControl?.real){globalThis.cameraControl.open();return;}
  if(bridge.sequence.active)return;
  const values = [100, 200, 400, 800, 1600, 3200];
  state.iso = values[(values.indexOf(state.iso) + 1) % values.length]; $('#iso-value').textContent = state.iso;
  toast('ISO fictício ' + state.iso + '.');
});
$('#exposure-button').addEventListener('click', () => globalThis.cameraControl?.real ? globalThis.cameraControl.open() : utility('Exposição fictícia', '<label>Tempo · segundos<input id="exposure-input" type="number" min="0.001" max="3600" step="any" value="' + state.exposure + '"></label><button id="exposure-save" class="green">Aplicar no protótipo</button><small>Sem comunicação com a câmera.</small>', () => {
  $('#exposure-save').addEventListener('click', () => {
    const input = $('#exposure-input');
    if (!input.reportValidity()) return;
    const value = input.valueAsNumber;
    if (!Number.isFinite(value) || value < .001 || value > 3600) { toast('Informe uma exposição entre 0,001 e 3600 s.'); return; }
    if(bridge.sequence.active){toast('Conclua ou cancele a sequência antes de alterar a exposição.');return;}
    state.exposure = value; $('#exposure-value').textContent = value.toLocaleString('pt-BR') + ' s';
    $('#utility-panel').hidden = true; toast('Exposição fictícia ajustada.');
  });
}));
$('#download-button').addEventListener('click', () => globalThis.cameraControl?.real ? globalThis.cameraControl.open() : toast('Não existem capturas para salvar. A imagem exibida é uma demonstração local.'));
async function fullscreen() {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else if (document.documentElement.requestFullscreen) await document.documentElement.requestFullscreen();
    else toast('Tela cheia indisponível. Use o navegador em paisagem.');
  } catch { toast('Tela cheia não permitida pelo navegador.'); }
}
$('#fullscreen-button').addEventListener('click', fullscreen);
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape') return;
  if (state.drag) endGesture(true);
  closeFraming(); hideMount(); $('#utility-panel').hidden = true;
});
$('#sky').addEventListener('load', positionImage);
$('#sky').addEventListener('error', () => toast('Imagem local não encontrada. Confira a cópia dos assets.'));
window.addEventListener('resize', () => { if (gesture.points.size) endGesture(true); positionImage(); });
if (typeof ResizeObserver !== 'undefined') new ResizeObserver(positionImage).observe($('#stage'));
refreshRotation(); positionImage();
// Sem fetch, WebSocket, registro de service worker ou integração real.
// Perfis simulados podem persistir apenas neste navegador.
// Todos os assets são relativos a /pwa/ na publicação futura.

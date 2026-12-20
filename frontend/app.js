/* Astroberry PWA: real equipment controls and independent optical planning. */
'use strict';
const $ = selector => document.querySelector(selector);
const F = globalThis.AstroFraming;
class HardwareBridge {
  constructor(){
    this.simulated=false;this.rotatorAngle=0;
    this.sequence={get active(){
      const c=globalThis.cameraControl,r=c?.data?.run;
      return Boolean(c?.busy||r&&!['Idle','Complete','Aborted','Error'].includes(r.state)||globalThis.mountControlUI?.active||globalThis.plateAlignmentUI?.active||globalThis.polarAlignmentUI?.snapshot?.state==='solving');
    },get status(){return this.active?'running':'idle';}};
  }
  async rotateTo(){throw Error('Rotator driver not integrated. Planning only.');}
  async gotoTarget(){throw Error('Use the native Ekos mount controls.');}
  capture(){throw Error('Use the native Ekos camera controls.');}
}
const bridge = new HardwareBridge();
let rotation = new F.RotationModel(bridge.rotatorAngle);
const state = { target:null, camera: F.CAMERA, focal: 50, iso: 800, exposure: 2, quantity: 5, mode: 'Única', format:'FITS', frameType:'LIGHT', framing: false, drag: null, toastTimer: null };
const degrees = n => n.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '°';
const rotationDegrees = n => n.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1, signDisplay: 'exceptZero' }) + '°';
function toast(message, context = 'ASTROBERRY') {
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
  if(!framingViewActive())return;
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
function framingViewActive(){return $('#stage').classList.contains('planetarium-mode')||$('#stage').classList.contains('live-mode');}
function syncFrameVisibility(){
  const allowed=framingViewActive(),visible=allowed&&state.framing;
  $('#fov-frame').hidden=!visible;
  if($('#stage').classList.contains('framing-active')!==visible)$('#stage').classList.toggle('framing-active',visible);
  for(const id of ['#framing-button','#rotator-button'])if($(id))$(id).disabled=!allowed;
  if(!allowed&&!$('#framing-panel').hidden)closeFraming();
  positionImage();
}
function refreshRotation() {
  const value = rotation.desiredAngle;
  $('#fov-caption').textContent = 'CAMPO · ' + state.focal.toLocaleString('pt-BR') + ' mm';
  $('#fov-frame').style.setProperty('--angle', displayFieldAngle() + 'deg');
  $('#fov-frame').setAttribute('aria-valuenow', value.toFixed(1));
  $('#fov-frame').setAttribute('aria-valuetext',rotationDegrees(value)+' planejado; sem leitura de rotacionador');
  $('#fov-angle').textContent = rotationDegrees(value);
  $('#desired-readout').textContent = rotationDegrees(value);
  $('#reported-readout').textContent = '\u2014';
  // Não sobrescrever o campo enquanto o usuário estiver digitando.
  if (document.activeElement !== $('#angle-input')) $('#angle-input').value = value.toFixed(1);
  $('#fov-frame').classList.toggle('busy', rotation.pending);
  const busy = rotation.pending || Boolean(state.drag);
  ['#rotation-confirm', '#rotation-cancel', '#angle-input', '#angle-minus', '#angle-plus', '#focal-length'].forEach(id => { $(id).disabled = busy; });
  document.querySelectorAll('[data-rotation-preset]').forEach(button => { button.disabled = busy; });
  $('#angle-minus').disabled = busy || value <= F.ROTATION_MIN;
  $('#angle-plus').disabled = busy || value >= F.ROTATION_MAX;
  $('#rotation-confirm').disabled=true;$('#rotation-confirm').textContent='Rotacionador indisponivel';
  if(typeof positionSessionCounter==='function')positionSessionCounter();
  $('#field-readout').textContent = degrees(F.fieldOfView(state.focal, state.camera).width) + ' × ' + degrees(F.fieldOfView(state.focal, state.camera).height);
  globalThis.rotatorUI?.render();
}
function desired(angle) {
  try {
    rotation.setDesired(angle);
    $('#rotation-status').textContent = 'ângulo ajustado.';
    refreshRotation();
  } catch (error) { toast(error.message); }
}
function positionImage() {
  const stage = $('#stage'), frames=$('#live-frames'), live=frames&&!frames.hidden?{naturalWidth:frames.width,naturalHeight:frames.height}:$('#live-image'), image = stage.classList.contains('live-mode')&&live?.naturalWidth?live:$('#sky');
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
$('#rotation-confirm').disabled=true;
$('#rotation-cancel').addEventListener('click', () => {
  rotation.cancel(); refreshRotation();
  $('#angle-input').value = rotation.desiredAngle.toFixed(1);
  $('#rotation-status').textContent = 'Planejamento cancelado. Sem comando ao rotacionador.';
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
function histogramToggle(){ $('#histogram').hidden=true;const h=$('#capture-preview-hist');if($('#stage').classList.contains('capture-preview-mode')&&h)h.hidden=!h.hidden;else toast('Abra uma imagem real para ver o histograma.');}
$('#histogram-button').addEventListener('click',histogramToggle);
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
function utility(title, markup, callback) {
  closeFraming(); hideMount();
  $('#utility-panel').classList.remove('profile-editor','capture-panel','atlas-panel','mosaic-panel','files-panel','focus-panel');
  $('#utility-title').textContent = title; $('#utility-body').innerHTML = markup;
  $('#utility-panel').hidden = false;
  callback?.();
}
$('#utility-close').addEventListener('click', () => { $('#utility-panel').hidden = true; setExpanded('#options-button', false); });
$('#connection-button').addEventListener('click', () => globalThis.ekosSessionUI?.open());
$('#camera-button').addEventListener('click', () => openCamera());
$('#focus-button').addEventListener('click',()=>globalThis.focusUI?.open());
$('#atlas-button').addEventListener('click',()=>globalThis.skyMenuUI?skyMenuUI.open():showPlanetarium());
$('#solve-button').addEventListener('click', () => globalThis.plateAlignmentUI?.open());
function options() {
  utility('Ajustes', '<button id="option-profiles">Equipamentos</button><button id="option-fullscreen">Alternar tela cheia</button><button id="option-fit">Ajustar imagem à tela</button><button id="option-frame">Abrir enquadramento</button><button id="option-hide-frame">Ocultar campo de visão</button>', () => {
    $('#option-profiles').addEventListener('click', openProfiles);
    $('#option-fullscreen').addEventListener('click', fullscreen);
    $('#option-fit').addEventListener('click', () => { positionImage(); toast('Imagem integral, sem recorte ou deformação.'); });
    $('#option-frame').addEventListener('click', openFraming);
    $('#option-hide-frame').addEventListener('click', () => { setFrameVisible(false); toast('Campo de visão oculto.'); });
  });
}
$('#options-button').addEventListener('click', options); $('#settings-button').addEventListener('click', options);
$('#iso-button').addEventListener('click',()=>cameraControl.open());
$('#exposure-button').addEventListener('click',()=>cameraControl.open());
$('#download-button').addEventListener('click',()=>captureFilesUI.open());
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
// Leituras e comandos nativos usam somente a ponte isolada em /pwa/.
// Perfis ópticos locais são planejamento, separados da conexão Ekos.

// View changes may come from photo preview, live video, or the planetarium.
new MutationObserver(syncFrameVisibility).observe($('#stage'),{attributes:true,attributeFilter:['class']});
syncFrameVisibility();

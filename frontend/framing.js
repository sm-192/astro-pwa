/* Astroberry PWA v2 — geometria e estado. Sem dependências, rede ou hardware. */
(function (root) {
  'use strict';
  const CAMERA = Object.freeze({ width: 4752, height: 3168, sensorWidthMm: 22.3, sensorHeightMm: 14.9 });
  const normalize = angle => ((Number(angle) % 360) + 360) % 360;
  const ROTATION_MIN = -90, ROTATION_MAX = 90;
  function validateAngle(angle) {
    if (!Number.isFinite(Number(angle))) throw new RangeError('Ângulo inválido.');
    return Math.round(Math.max(ROTATION_MIN, Math.min(ROTATION_MAX, Number(angle))) * 10) / 10 || 0;
  }
  function fieldOfView(focalLength, camera = CAMERA) {
    const focal = Number(focalLength);
    if (!Number.isFinite(focal) || focal < 8 || focal > 4000) throw new RangeError('Use uma distância focal entre 8 e 4000 mm.');
    if (![camera.sensorWidthMm, camera.sensorHeightMm].every(n => Number.isFinite(n) && n > 0 && n <= 100)) throw new RangeError('Dimensões do sensor inválidas.');
    return {
      width: 2 * Math.atan(camera.sensorWidthMm / (2 * focal)) * 180 / Math.PI,
      height: 2 * Math.atan(camera.sensorHeightMm / (2 * focal)) * 180 / Math.PI
    };
  }
  function containedRect(width, height, imageWidth, imageHeight) {
    if (![width, height, imageWidth, imageHeight].every(n => Number.isFinite(n) && n > 0)) {
      return { x: 0, y: 0, width: 0, height: 0 };
    }
    const scale = Math.min(width / imageWidth, height / imageHeight);
    const w = imageWidth * scale, h = imageHeight * scale;
    return { x: (width - w) / 2, y: (height - h) / 2, width: w, height: h };
  }
  function overlaySize(width, height, focalLength, camera = CAMERA) {
    fieldOfView(focalLength, camera);
    if (![camera.width, camera.height].every(n => Number.isFinite(n) && n > 0)) throw new RangeError('Resolução inválida.');
    const ratio = camera.width / camera.height;
    // Sem WCS: tamanho visual apenas ilustrativo, limitado para caber em qualquer ângulo.
    const diagonal = Math.max(0, Math.min(width * .64, height * .78));
    const focalScale = Math.max(.3, Math.min(1, 50 / Number(focalLength)));
    const w = diagonal * focalScale / Math.sqrt(1 + 1 / (ratio * ratio));
    return { width: w, height: w / ratio };
  }
  function fieldCorner(width, height, angle) {
    const a=Number(angle)*Math.PI/180;
    return {x:width/2*Math.cos(a)+height/2*Math.sin(a),y:width/2*Math.sin(a)-height/2*Math.cos(a)};
  }
  function gestureAngle(startDesired, startPointer, currentPointer) {
    const difference = currentPointer - startPointer;
    const delta = Math.atan2(Math.sin(difference), Math.cos(difference)) * 180 / Math.PI;
    return validateAngle(validateAngle(startDesired) + delta);
  }
  class TwoFingerRotation {
    constructor() { this.points = new Map(); this.active = false; this.initialAngle = null; }
    pointerDown(id, x, y, desiredAngle) {
      if (this.points.has(id) || this.points.size >= 2) return false;
      this.points.set(id, { x, y });
      if (this.points.size === 2) {
        this.initialAngle = validateAngle(desiredAngle);
        this.lastAngle = this.pairAngle(); this.accumulated = 0;
        this.active = this.lastAngle !== null;
      }
      return true;
    }
    pairAngle() {
      if (this.points.size !== 2) return null;
      const [a, b] = this.points.values();
      if (Math.hypot(b.x - a.x, b.y - a.y) < 12) return null;
      return Math.atan2(b.y - a.y, b.x - a.x);
    }
    pointerMove(id, x, y) {
      if (!this.points.has(id)) return null;
      this.points.set(id, { x, y });
      const angle = this.pairAngle();
      if (angle === null) return null;
      if (!this.active) { this.lastAngle = angle; this.accumulated = 0; this.active = true; return null; }
      let delta = angle - this.lastAngle;
      if (delta > Math.PI) delta -= 2 * Math.PI;
      if (delta < -Math.PI) delta += 2 * Math.PI;
      const next = validateAngle(this.initialAngle + (this.accumulated + delta) * 180 / Math.PI);
      // Discard excess at the stop: reversing fingers must respond immediately.
      this.accumulated = (next - this.initialAngle) * Math.PI / 180;
      this.lastAngle = angle;
      return next;
    }
    pointerUp(id) { this.points.delete(id); this.active = false; }
    reset() { this.points.clear(); this.active = false; this.initialAngle = null; }
  }
  class RotationModel {
    constructor(initialAngle = 0) {
      this.desiredAngle = validateAngle(initialAngle);
      this.reportedAngle = this.desiredAngle;
      this.pending = false;
    }
    setDesired(angle) {
      if (this.pending) throw new Error('Aguarde a simulação terminar.');
      this.desiredAngle = validateAngle(angle);
      return this.desiredAngle;
    }
    cancel() {
      if (this.pending) return false;
      this.desiredAngle = this.reportedAngle;
      return true;
    }
    async confirm(adapter) {
      if (this.pending) throw new Error('Rotação simulada já em andamento.');
      if (!adapter || adapter.simulated !== true || typeof adapter.rotateTo !== 'function') {
        throw new Error('Esta versão aceita exclusivamente um adaptador simulado.');
      }
      this.pending = true;
      const target = this.desiredAngle;
      try {
        const result = await adapter.rotateTo(target);
        if (!result || result.simulated !== true || !Number.isFinite(result.angle)) {
          throw new Error('Resposta simulada inválida.');
        }
        if (result.angle < ROTATION_MIN || result.angle > ROTATION_MAX) throw new RangeError('Resposta de rotação fora de −90° a +90°.');
        this.reportedAngle = validateAngle(result.angle);
        return this.reportedAngle;
      } finally {
        this.pending = false;
      }
    }
  }
  const api = Object.freeze({ CAMERA, normalize, rotationAngle:validateAngle, ROTATION_MIN, ROTATION_MAX, fieldOfView, containedRect, overlaySize, fieldCorner, gestureAngle, TwoFingerRotation, RotationModel });
  root.AstroFraming = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(globalThis);


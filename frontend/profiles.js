/* Perfis exclusivamente simulados, guardados somente neste navegador. */
(function (root) {
  'use strict';
  const KEY = 'astroberry.pwa.simulated-profiles.v1';
  const FORMAT = 'astroberry-pwa-simulated-profiles';
  const MAX_IMPORT_BYTES = 256 * 1024;
  const copy = value => JSON.parse(JSON.stringify(value));
  const DEFAULT = Object.freeze({
    id: 'default-canon', name: 'Meu equipamento · exemplo',
    camera: { type: 'dslr', model: 'Canon EOS 500D', width: 4752, height: 3168, sensorWidthMm: 22.3, sensorHeightMm: 14.9 },
    mount: 'OnStepX', mountConnection: { transport: 'bluetooth', bluetoothMode: 'unconfirmed' },
    focus: '', rotator: 'OnStepX · exemplo', focalLength: 50
  });
  function text(value, name, required = false) {
    if (typeof value !== 'string' || value.length > 80 || (required && !value.trim())) throw new Error('Confira o campo ' + name + '.');
    return value.trim();
  }
  function number(value, name, min, max, integer = false) {
    if (typeof value !== 'number' || !Number.isFinite(value) || value < min || value > max || (integer && !Number.isInteger(value))) throw new Error('Valor inválido: ' + name + '.');
    return value;
  }
  function validate(profile) {
    if (!profile || typeof profile !== 'object' || !profile.camera) throw new Error('Perfil inválido.');
    if (typeof profile.id !== 'string' || !/^[a-zA-Z0-9_-]{1,80}$/.test(profile.id)) throw new Error('Identificador de perfil inválido.');
    const camera = profile.camera;
    if (!['dslr', 'dedicated'].includes(camera.type)) throw new Error('Tipo de câmera inválido.');
    const connection = profile.mountConnection === undefined ? { transport: 'unspecified', bluetoothMode: 'unconfirmed' } : profile.mountConnection;
    if (!connection || !['unspecified','bluetooth','usb','network'].includes(connection.transport) || !['unconfirmed','classic-serial','ble'].includes(connection.bluetoothMode)) throw Error('Conexão da montagem inválida.');
    return {
      id: profile.id, name: text(profile.name, 'nome do perfil', true),
      camera: {
        type: camera.type, model: text(camera.model, 'modelo da câmera', true),
        width: number(camera.width, 'largura em pixels', 1, 50000, true),
        height: number(camera.height, 'altura em pixels', 1, 50000, true),
        sensorWidthMm: number(camera.sensorWidthMm, 'largura do sensor', .1, 100),
        sensorHeightMm: number(camera.sensorHeightMm, 'altura do sensor', .1, 100)
      },
      mount: text(profile.mount, 'montagem'), focus: text(profile.focus, 'foco'), rotator: text(profile.rotator, 'rotador'),
      mountConnection: { transport: connection.transport, bluetoothMode: connection.transport === 'bluetooth' ? connection.bluetoothMode : 'unconfirmed' },
      focalLength: number(profile.focalLength, 'distância focal', 8, 4000)
    };
  }
  function readBundle(source) {
    if (typeof source !== 'string' || new TextEncoder().encode(source).length > MAX_IMPORT_BYTES) throw Error('O arquivo deve ter no máximo 256 KB.');
    let bundle;
    try { bundle = JSON.parse(source.replace(/^\uFEFF/, '')); } catch { throw Error('JSON inválido. Selecione um arquivo exportado pela PWA.'); }
    if (!bundle || bundle.format !== FORMAT || bundle.version !== 1 || !Array.isArray(bundle.profiles) || bundle.profiles.length < 1 || bundle.profiles.length > 50) throw Error('Formato ou versão de perfis não suportado.');
    const records = bundle.profiles.map(validate);
    if (new Set(records.map(p => p.id)).size !== records.length || !records.some(p => p.id === bundle.activeId)) throw Error('Arquivo de perfis inconsistente. Nenhum perfil foi importado.');
    return records;
  }
  class ProfileStore {
    constructor(storage) {
      this.storage = storage; this.warning = ''; this.persisted = false; this.locked = false;
      this.records = [copy(DEFAULT)]; this.activeId = DEFAULT.id;
      try {
        const raw = storage?.getItem(KEY);
        if (raw) {
          const value = JSON.parse(raw);
          if (value.version !== 1 || !Array.isArray(value.profiles) || !value.profiles.length || value.profiles.length > 50) throw Error('Formato inválido.');
          const records = value.profiles.map(validate);
          if (new Set(records.map(p => p.id)).size !== records.length || !records.some(p => p.id === value.activeId)) throw Error('Perfis inconsistentes.');
          this.records = records; this.activeId = value.activeId; this.persisted = true;
        }
      } catch {
        this.locked = true;
        this.warning = 'Dados locais indisponíveis ou incompatíveis. O conteúdo anterior foi preservado; novos ajustes ficam apenas nesta sessão.';
      }
    }
    list() { return copy(this.records); }
    active() { return copy(this.records.find(p => p.id === this.activeId)); }
    exportBundle() {
      return JSON.stringify({ format: FORMAT, version: 1, exportedAt: new Date().toISOString(), activeId: this.activeId, profiles: this.records.map(validate) }, null, 2);
    }
    importBundle(source) {
      const imported = readBundle(source);
      if (this.records.length + imported.length > 50) throw Error('A importação ultrapassaria o limite de 50 perfis. Nenhum perfil foi alterado.');
      const ids = new Set(this.records.map(p => p.id));
      const names = new Set(this.records.map(p => p.name.toLowerCase()));
      const prefix = 'import-' + Date.now().toString(36) + '-';
      let sequence = 0;
      const additions = imported.map(profile => {
        let id;
        do { id = prefix + (++sequence); } while (ids.has(id));
        ids.add(id);
        let name = profile.name, serial = 0;
        while (names.has(name.toLowerCase())) {
          const suffix = ' (importado' + (++serial === 1 ? '' : ' ' + serial) + ')';
          name = profile.name.slice(0, 80 - suffix.length).trimEnd() + suffix;
        }
        names.add(name.toLowerCase());
        return { ...profile, id, name };
      });
      // Só modificar após validar o lote inteiro. Perfil ativo e originais são preservados.
      this.records = [...this.records, ...additions];
      this.persist();
      return { count: additions.length, ids: additions.map(p => p.id), persisted: this.persisted };
    }
    save(profile) {
      const valid = validate(profile);
      const index = this.records.findIndex(p => p.id === valid.id);
      if (index < 0 && this.records.length >= 50) throw Error('Limite de 50 perfis locais atingido.');
      const records = copy(this.records);
      if (index < 0) records.push(valid); else records[index] = valid;
      this.records = records; this.activeId = valid.id; this.persist();
      return this.active();
    }
    select(id) {
      if (!this.records.some(p => p.id === id)) throw Error('Perfil não encontrado.');
      this.activeId = id; this.persist(); return this.active();
    }
    persist() {
      this.persisted = false;
      if (this.locked || !this.storage) {
        if (!this.warning) this.warning = 'Armazenamento indisponível. Ajustes mantidos apenas nesta sessão.';
        return;
      }
      try {
        this.storage.setItem(KEY, JSON.stringify({ version: 1, activeId: this.activeId, profiles: this.records }));
        this.persisted = true; this.warning = '';
      } catch { this.warning = 'Não foi possível salvar neste navegador. Ajustes mantidos apenas nesta sessão.'; }
    }
  }
  function fromObservedCamera(base, equipment) {
    const profile=validate(base),v=equipment?.values;
    if(!equipment?.propertiesKnown||typeof equipment.name!=='string'||!equipment.name.trim()||!v)throw Error('Câmera observada indisponível.');
    for(const key of ['sensorWidthPx','sensorHeightPx','pixelWidthUm','pixelHeightUm'])if(typeof v[key]!=='number'||!Number.isFinite(v[key])||v[key]<=0)throw Error('Dimensões completas do sensor não foram informadas pelo driver.');
    const candidate={...profile,id:'observed-draft',name:(equipment.name.slice(0,55)+' · leitura Ekos').slice(0,80),camera:{...profile.camera,model:equipment.name.slice(0,80),width:v.sensorWidthPx,height:v.sensorHeightPx,sensorWidthMm:v.sensorWidthPx*v.pixelWidthUm/1000,sensorHeightMm:v.sensorHeightPx*v.pixelHeightUm/1000}};
    const result=validate(candidate);result.id='';return result;
  }
  const api = Object.freeze({ KEY, FORMAT, MAX_IMPORT_BYTES, DEFAULT, validate, readBundle, ProfileStore, fromObservedCamera });
  root.AstroProfiles = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(globalThis);

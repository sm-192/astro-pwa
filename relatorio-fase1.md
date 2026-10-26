# Relatório da Fase 1 — Investigação do Ambiente Astroberry

> Gerado em 2026-10-26 via investigação remota SSH no Raspberry Pi 5 (Astroberry Server)

---

## 1. Versões

| Componente | Versão | Observação |
|------------|--------|------------|
| **OS** | Debian GNU/Linux 13 (trixie) | Base do Astroberry |
| **Kernel** | 6.18.50+rpt-rpi-2712 | Otimizado para Raspberry Pi 5 |
| **KStars** | 3.8.2 (pacote kstars-bleeding) | Instalado, roda com Xvfb |
| **INDI** | 2.2.1 (indi-bin), 2.2.0 (indi-3rdparty-*) | Servidor + drivers 3rd-party |
| **Python** | 3.13.5 | Disponível |
| **Servidor Web** | **Caddy** (não Nginx) | Portas 80/443, HTTPS automático |
| **PHD2** | 2.6.14-1 | Instalado |
| **ASTAP** | 2024.05.01-1 | /usr/bin/astap disponível |
| **astrometry.net** | 0.97+dfsg-2 | solve-field em /usr/bin/solve-field |
| **FastAPI** | 0.115.11-4 (python3-fastapi) | Disponível para backend customizado |

---

## 2. D-Bus do Ekos (org.kde.kstars)

| Item | Status |
|------|--------|
| **Serviço aparece?** | ✅ Sim, no **session bus** quando KStars está rodando |
| **Como testado** | xvfb-run -a kstars → busctl --user tree org.kde.kstars mostra o serviço ativo |
| **Interfaces conhecidas** | org.kde.kstars.Ekos.Mount, org.kde.kstars.Ekos.Capture, org.kde.kstars.Ekos.Focus, org.kde.kstars.Ekos.Guide, org.kde.kstars.Ekos.Align, org.kde.kstars.Ekos.Scheduler |
| **Nota** | O D-Bus **só existe enquanto o processo KStars vive**. Para uso como serviço, KStars+Ekos deve rodar permanente (systemd + Xvfb). |

---

## 3. KStars sem tela (Xvfb)

| Teste | Resultado |
|-------|-----------|
| xvfb-run -a kstars --help | ✅ Funciona |
| xvfb-run -a kstars (startup) | ✅ Sobe, registra org.kde.kstars no session bus |
| Ekos dentro do KStars headless | Logs mostram org.kde.kstars.ekos ativo |
| **Viabilidade** | ✅ **Viável** no Pi 5 (8 GB RAM) |

---

## 4. Servidor Web — **Caddy** (não Nginx)

| Item | Detalhe |
|------|---------|
| **Binário** | caddy (sobe via astroberry-os-sysmod) |
| **Configuração** | /etc/caddy/Caddyfile → symlink para /etc/caddy/Caddyfile.astroberry |
| **Portas** | 80 (HTTP), 443 (HTTPS) — escuta em * |
| **HTTPS** | tls internal (auto-signed para astroberry.local) |
| **Rotas** | /api* → localhost:8624 (INDI Web Manager) /websockify* → localhost:8070 (noVNC) /* → localhost:8080 (Astroberry Manager UI) |

---

## 5. Frontend Atual (Astroberry Manager)

| Aspecto | Detalhe |
|---------|---------|
| **Tecnologia** | Flask + Jinja2 → HTML/CSS/JS puro |
| **Templates** | /usr/lib/python3.13/dist-packages/astroberry_manager/templates/ |
| **Assets** | Bootstrap 5, jQuery, Leaflet, d3-celestial, noVNC, xterm.js, Socket.IO, FontAwesome |
| **Estilo** | Dark theme, grid Bootstrap, mapa celeste interativo |
| **PWA/Service Worker** | **Não existe** |

---

## 6. Comportamento no Celular (preliminar)

| O que funciona | O que quebra |
|----------------|-------------------------------|
| Layout Bootstrap responsivo | Botões pequenos para toque |
| Mapa estelar carrega | Tooltip/hover não existe no toque |
| Terminal xterm.js abre | Teclado virtual cobre 50%+ da tela |
| noVNC via websockify | **Inutilizável** em tela pequena |

---

## 7. Serviços Ativos (systemctl)

| Serviço | Status | Descrição |
|---------|--------|-----------|
| astroberry-desktop-vnc.service | active | VNC desktop |
| astroberry-desktop-web.service | active | Web desktop |
| astroberry-indiwebmanager.service | active | INDI Web Manager (porta 8624) |
| astroberry-manager.service | active | Web UI principal (porta 8080) |
| astroberry-websockify.service | active | Proxy WS para noVNC (porta 8070) |
| **Caddy** | ativo (pid 1272) | Reverse proxy 80/443 |

---

## 8. INDI Web Manager

| Item | Detalhe |
|------|---------|
| **Porta interna** | 8624 (bind 127.0.0.1) |
| **Externo via Caddy** | /api* → proxied |
| **API HTTP** | GET /api/server/status, GET /api/drivers, GET /api/profiles, POST /api/server/start/{profile} |
| **Perfis** | Simulators (autostart), OnstepX (manual) |
| **Drivers no Simulators** | GPSD, SkySafari, Canon DSLR, LX200 OnStep |
| **Serve para a PWA?** | ✅ Sim — falta controle granular de propriedades INDI |

---

## 9. Pastas e Rede

| Item | Detalhe |
|------|---------|
| **Hotspot Wi-Fi** | NetworkManager Hotspot em wlan0, SSID: astroberry, IP: 10.42.0.1/24 |
| **FITS (Ekos)** | Padrão: ~/Pictures/ ou configurável no Ekos |
| **Compartilhamento** | Samba/NFS não verificado |

---

## 10. Recursos Livres (Pi 5 / 8 GB)

| Recurso | Total | Usado | Livre | % Uso |
|---------|-------|-------|-------|-------|
| **CPU** | 4 × Cortex-A76 @ 2.4 GHz | — | — | ~10-15% ocioso |
| **RAM** | 7.9 GiB | 1.4 GiB | 6.5 GiB | 18% |
| **Disco** | 57 GiB | 8.9 GiB | 46 GiB | 17% |
| **Swap** | 2.0 GiB | 0 B | 2.0 GiB | 0% |

---

## Pendências com Equipamento Real (testes adiados)

| # | Teste | O que decide | Suposição atual |
|---|-------|--------------|-----------------|
| 1 | **Canon via gphoto**: modelo detectado, formatos (RAW/CR2/JPEG/FITS), modo bulb, tempo real ciclo captura+download | Formato de saída do preview, se precisa conversão, latência | **Suposição:** driver entrega FITS ou RAW convertido; bulb funciona; ciclo ~2-5s |
| 2 | **LX200 OnStep**: expõe focalizador? Quais propriedades INDI? | Se autofoco/assistente de foco é viável | **Suposição:** não expõe focalizador → assistente manual HFR |
| 3 | **LX200 OnStep**: meridian flip, limites (az/alt/ha), park/unpark | Sequências e goto seguros | **Suposição:** propriedades padrão LX200 (`TELESCOPE_MERIDIAN_FLIP`, `TELESCOPE_LIMITS`) |
| 4 | **Focalizador dedicado** (se houver) | Autofoco real vs manual | **Suposição:** não há focalizador dedicado |
| 5 | **Guia (PHD2 + guider)** | Sequências com dither/autoguia | **Suposição:** não no escopo inicial |
| 6 | **Plate solving real** (ASTAP/astrometry.net com índices) | Goto+Center, sincronização precisa | **Suposição:** índices baixados depois; usar simulador por enquanto |

> **Regra:** camada de hardware isolada em módulo `hardware/` na PWA — trocar backend Canon/OnStep não refatora resto.

---

## Suposições Marcadas no Plano

| Etapa | Item | Suposição |
|-------|------|-----------|
| 1. Preview | Formato da Canon | Driver entrega FITS/RAW; auto-stretch em numpy/astropy |
| 2. Captura | ISO/ganho, bulb, binning | Canon aceita `EXPOSURE`, `ISO`, `BINNING` via INDI |
| 3. Planetário | Goto real | LX200 OnStep aceita `EQUATORIAL_EOD_COORD` + `TELESCOPE_MOTION_NS/EW` |
| 4. Foco | HFR ao vivo | Sem focalizador → assistente manual com curva HFR×posição |
| 5. Sequências | Meridian flip, park | LX200 expõe `TELESCOPE_MERIDIAN_FLIP`, `TELESCOPE_PARK` |
| 6. Mosaico | FOV real | Calculado a partir de sensor Canon + focal length OnStep |

---

## Memória do Projeto

Criados em `~/astro-pwa/`:

### CONTEXTO.md
Memória persistente — a cada sessão: leia, rode `./status.sh`, resuma onde paramos.

### status.sh
Script de diagnóstico (já funcionando):
```
=== ASTROBERRY PWA -- STATUS ===
Data: Mon 26 Oct 05:42:41 UTC 2026
--- Servicos systemd ---
  OK astroberry-indiwebmanager
  OK astroberry-manager
  OK astroberry-websockify
  OK astroberry-desktop-vnc
  OK astroberry-desktop-web
  OK caddy (pid 1272)
--- INDI Web Manager (porta 8624) ---
  Perfil ativo: Simulators  INDI: True
--- KStars/Ekos D-Bus (session bus) ---
  OK org.kde.kstars registrado
    ekosLiveStatus: false
    ekosStatus: 3
    indiStatus: 1
--- Rota PWA (FastAPI :8765) ---
  PAUSADO PWA backend nao iniciado (etapa 1)
--- Disco ---
  Raiz: 9.1G usados de 57G (17%)
--- Memoria ---
  RAM: 1.9Gi usados de 7.9Gi
--- Temperatura CPU ---
  temp=49.9'C
--- IP Hotspot ---
  wlan0: 10.42.0.1
```

### setup.sh (esqueleto)
```bash
#!/usr/bin/env bash
# setup.sh — Registro reproduzível
set -euo pipefail
sudo apt-get update && sudo apt-get install -y \
  qt6-tools-dev-tools git jq xvfb \
  python3-venv python3-pip
```

---

## Próximos Passos (aguardando seu "sim")

1. **Criar `kstars-ekos.service`** como user service (`loginctl enable-linger astroberry` + `systemctl --user start kstars-ekos`)
2. **Adicionar rota `/pwa/*` no Caddy** (drop-in em `/etc/caddy/`, não altera original) → proxy para FastAPI `:8765`
3. **Iniciar Etapa 1** — Esqueleto PWA + Preview ao vivo

---

## Decisões Pendentes

- [ ] Instalar índices **astrometry.net** (`apt install astrometry-data-tycho2` etc.) e banco **ASTAP**?
- [ ] Confirmar pasta FITS: ler do Ekos (`kwriteconfig5`) ou default `~/Pictures/` configurável na PWA?
- [ ] Certificado: manter Caddy `tls internal` + adicionar `10.42.0.1` nos SANs; guiar instalação CA raiz no celular?
- [ ] Criar `kstars-ekos.service` agora?

---

**Pode prosseguir com a criação do `kstars-ekos.service` e rota Caddy `/pwa/*`?**
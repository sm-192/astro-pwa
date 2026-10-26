# CONTEXTO.md — Memória do Projeto Astroberry PWA

> **Como usar:** a cada nova sessão, leia este arquivo primeiro, rode `./status.sh`, resuma em poucas linhas onde paramos e proponha o próximo passo antes de agir. Atualize este arquivo ao fim de cada etapa e faça commit.

---

## 1. Objetivo e Escopo
Estender a **interface web atual do Astroberry** (a página em `astroberry.local`, servida por Caddy → Flask Astroberry Manager na porta 8080) com recursos de controle estilo ASIAIR/StellarMate:
- PWA instalável, mobile-first, modo noturno vermelho
- **100% local/offline** (campo sem internet)
- Mesma visual e disposição do Astroberry atual
- Sem mexer nos arquivos originais do `astroberry-server-wui` (atualizações `apt` não apagam nada)
- noVNC continua existindo para acesso esporádico ao desktop

**Recursos desejados (ordem de prioridade ajustada):**
1. Preview ao vivo (loop captura simulador/Canon, auto-stretch, JPEG leve no celular)
2. Captura e montagem (exposição, ISO/ganho, binning, goto, sincronizar, parar/estacionar)
3. Planetário offline (estilo Stellarium) com toque no objeto, Goto / Goto+Center, FOV do equipamento desenhado
4. Assistente de foco manual com HFR ao vivo (sem focalizador confirmado)
5. Sequências (plano alvo/filtros/exposição/qtd/dither/autofoco a cada N/meridian flip), rodando no Pi, sobrevivendo a queda de Wi-Fi
6. Mosaico (painéis a partir de FOV, overlap, rotação, ajustados no planetário)

Também desejável: guiagem (PHD2) e plate solving (ASTAP/astrometry.net) integrados.

---

## 2. Equipamento Real
| Componente | Driver INDI | Status |
|------------|-------------|--------|
| Montagem OnStepX | `indi_lx200_OnStep` (LX200 OnStep) | Perfil **Simulators** (nome enganoso — contém equipamento real) |
| Câmera Canon DSLR | `indi_canon_ccd` (gphoto) | Mesmo perfil |
| GPS | `indi_gpsd` | Mesmo perfil |
| SkySafari | `indi_skysafari` | Mesmo perfil |
| Roda de filtros | — | **Não tem** |
| Focalizador | `indi_lx200_OnStep` pode expor? | **A confirmar com equipamento ligado** |
| Guia / autoguia | PHD2 instalado | **A confirmar** |

> **Perfis INDI:** `Simulators` (id=1, autostart=1, autoconnect=1) já contém os 4 drivers acima. `OnstepX` (id=3) é perfil alternativo vazio.

---

## 3. Decisões Tomadas e Motivo
| Decisão | Motivo |
|---------|--------|
| **Caddy no lugar de Nginx** | Astroberry Server usa Caddy (portas 80/443, `tls internal`). Não mexer no Caddyfile original — criar drop-in em `/etc/caddy/`. |
| **Certificado Caddy interno + IP 10.42.0.1** | Service Worker/PWA exige HTTPS. Caddy gera cert auto-assinado para `astroberry.local`. Adicionar `10.42.0.1` nos SANs. Guiar instalação da CA raiz no celular. |
| **Pasta FITS configurável na PWA** | Ekos salva em `~/Pictures/` ou configurável. Ler do Ekos (`kwriteconfig5`) ou permitir override. |
| **Senha do hotspot fora do repo** | Segurança — não comitar segredos. |
| **Setup versionado em `~/astro-pwa/setup.sh`** | Reprodutibilidade: tudo que instalar/configurar fica scriptado, commit a cada etapa. |
| **kstars-ekos.service como user service + loginctl enable-linger** | KStars+Ekos headless precisa D-Bus de sessão. `Xvfb` + `dbus-run-session` ou `loginctl enable-linger astroberry`. |
| **Aproveitar Astroberry Manager + d3-celestial** | Já tem Flask + Socket.IO + PyIndi + d3-celestial (dados locais até mag 14). Não reescrever — estender. |

---

## 4. Arquitetura Atual
| Serviço | Porta | Descrição |
|---------|-------|-----------|
| **Caddy** | 80, 443 | Reverse proxy, TLS interno, rotas: `/api*`→8624, `/websockify*`→8070, `/*`→8080 |
| **astroberry-manager** (Flask) | 8080 | UI principal, templates em `/usr/lib/python3.13/dist-packages/astroberry_manager/templates/`, assets em `assets/`, Socket.IO em `/socket.io/` |
| **astroberry-indiwebmanager** (FastAPI) | 8624 | API INDI: `/api/server/start/{profile}`, `/api/server/status`, `/api/drivers`, `/api/profiles`, `/api/devices` |
| **astroberry-websockify** | 8070 | noVNC WebSocket proxy |
| **KStars/Ekos** | — | Roda headless com `xvfb-run`, D-Bus `org.kde.kstars` no session bus. Objetos: `/KStars/Ekos`, `/KStars/Ekos/Scheduler`, `/KStars/INDI`, `/KStars/INDI/GenericDevice/N` |
| **INDI Server** | 7624 | Iniciado pelo indi-web-manager com drivers do perfil ativo |

**Caminhos importantes:**
- Templates: `/usr/lib/python3.13/dist-packages/astroberry_manager/templates/`
- Assets (JS/CSS): `/usr/lib/python3.13/dist-packages/astroberry_manager/assets/`
- d3-celestial data: `/usr/lib/python3.13/dist-packages/astroberry_manager/assets/js/d3-celestial/data/` (estrelas até mag 14, DSOs, constelações — **100% local**)
- equipment.py: `/usr/lib/python3.13/dist-packages/astroberry_manager/equipment.py` (PyIndi → Socket.IO bridge)
- Caddyfile: `/etc/caddy/Caddyfile.astroberry` (symlink em `/etc/caddy/Caddyfile`)
- Perfis INDI: `/home/astroberry/.indi/profiles.db` (SQLite: tabela `profile` e `driver`)

---

## 5. Estado Atual
| Item | Status |
|------|--------|
| **Fase 1 Investigação** | ✅ Concluída — relatório em `~/astro-pwa/relatorio-fase1.md` |
| **qdbus-qt6 instalado** | ✅ Permite introspecção D-Bus Ekos |
| **Perfil Simulators ativo** | ✅ Drivers: GPSD, SkySafari, Canon DSLR, LX200 OnStep |
| **KStars/Ekos headless** | ✅ Sobe com `xvfb-run -a kstars`, registra `org.kde.kstars` no session bus |
| **D-Bus Ekos introspectado** | ✅ `/KStars/Ekos` (start/stop/setProfile/connectDevices), `/KStars/Ekos/Scheduler` (loadScheduler/setSequence/start/stop), `/KStars/INDI` (get/setNumber/Switch/Text/BLOB), dispositivos INDI em `/KStars/INDI/GenericDevice/N` |
| **Módulos Ekos (Mount/Capture/Focus/Guide/Align)** | ⚠️ **Não são objetos D-Bus separados** — controle fino via `/KStars/INDI` (propriedades INDI brutas) |
| **ASTAP / astrometry.net** | ⚠️ Binários instalados, **índices/bancos NÃO instalados** (precisam download/criação) |
| **PWA / setup.sh / CONTEXTO.md** | 🔄 **Em criação agora** |
| **Backup do Pi** | ⏸️ Pulado a pedido (reconfigurável do zero) |

**Próximo passo exato:** Criar `setup.sh` versionado, criar `status.sh`, atualizar relatório com seções "Pendências com equipamento real" e "Suposições", commit inicial.

---

## 6. Pendências com Equipamento Real (testes adiados)
| # | Teste | O que decide | Suposição atual |
|---|-------|--------------|-----------------|
| 1 | Canon via gphoto: modelo detectado, formatos (RAW/CR2/JPEG/FITS), modo bulb, tempo real ciclo captura+download | Formato de saída do preview, se precisa conversão, latência | **Suposição:** driver entrega FITS ou RAW convertido; bulb funciona; ciclo ~2-5s |
| 2 | LX200 OnStep: expõe focalizador? Quais propriedades INDI? | Se autofoco/assistente de foco é viável | **Suposição:** não expõe focalizador → assistente manual HFR |
| 3 | LX200 OnStep: meridian flip, limites (az/alt/ha), park/unpark | Sequências e goto seguros | **Suposição:** propriedades padrão LX200 (`TELESCOPE_MERIDIAN_FLIP`, `TELESCOPE_LIMITS`) |
| 4 | Focalizador dedicado (se houver) | Autofoco real vs manual | **Suposição:** não há focalizador dedicado |
| 5 | Guia (PHD2 + guider) | Sequências com dither/autoguia | **Suposição:** não no escopo inicial |
| 6 | Plate solving real (ASTAP/astrometry.net com índices) | Goto+Center, sincronização precisa | **Suposição:** índices baixados depois; usar simulador por enquanto |

> **Regra:** camada de hardware isolada em módulo `hardware/` na PWA — trocar backend Canon/OnStep não refatora resto.

---

## 7. Como Retomar Após Reinício do Pi
```bash
# 1. Subir perfil INDI (Simulators = equipamento real)
curl -X POST http://localhost:8624/api/server/start/Simulators

# 2. Subir KStars/Ekos headless (user service ou manual)
loginctl enable-linger astroberry  # uma vez só
systemctl --user start kstars-ekos.service  # ou manual:
# cd /home/astroberry && xvfb-run -a kstars &

# 3. Verificar D-Bus
qdbus6 --session org.kde.kstars /KStars/Ekos

# 4. Verificar serviços
systemctl status astroberry-indiwebmanager astroberry-manager astroberry-websockify caddy

# 5. PWA (quando existir)
systemctl --user status astro-pwa-backend  # FastAPI :8765
```

---

## 8. Regras e Armadilhas Encontradas
- **Não mexer em `/usr/lib/python3.13/dist-packages/astroberry_manager/`** — updates `apt` apagam. PWA em `~/astro-pwa/`, rota extra no Caddy.
- **D-Bus Ekos só vive com KStars rodando** — precisa service persistente.
- **Módulos Ekos não tem D-Bus próprio** — controle via propriedades INDI brutas (`/KStars/INDI` get/setNumber/Switch/Text/BLOB).
- **Perfil "Simulators" contém equipamento real** — nome enganoso.
- **ASTAP/astrometry.net sem índices** — precisam `apt install astrometry-data-tycho2` etc. ou download manual.
- **Caddy `tls internal`** — cert auto-assinado; celular precisa confiar na CA raiz do Caddy (exportar `~/.local/share/caddy/pki/authorities/local/root.crt`).
- **Service Worker/PWA exige HTTPS** — `astroberry.local` + `10.42.0.1` nos SANs do cert.
- **Wi-Fi hotspot = 10.42.0.1/24** — IP fixo do Pi no modo AP.
- **FITS folder** — ler do Ekos (`kwriteconfig5 --file ekosrc --group Capture --key saveDir`) ou default `~/Pictures/`.
- **Simulador INDI** — útil para dev sem equipamento; perfil já existe.

---

*Última atualização: 2026-10-26 — fim da Fase 1 investigação, início setup versionado*
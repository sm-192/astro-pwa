# Documento histórico — não executar instruções de instalação

# Astroberry PWA

> Interface web mobile-first (PWA) para controle de equipamento astronômico no Astroberry Server — estilo ASIAIR/StellarMate, 100% local/offline.

![preview](docs/preview.png)

## ✨ Recursos

| Etapa | Funcionalidade | Status |
|-------|----------------|--------|
| 1 | **Preview ao vivo** (loop FITS → auto-stretch → JPEG via WebSocket) | 🔄 Em desenvolvimento |
| 2 | **Captura e montagem** (exposição, ISO, binning, goto, sync, park) | ⏳ Planejado |
| 3 | **Planetário offline** (toque → Goto/Goto+Center, FOV equipamento) | ⏳ Planejado |
| 4 | **Assistente de foco** (HFR ao vivo, curva de foco) | ⏳ Planejado |
| 5 | **Sequências** (plano, dither, meridian flip, sobrevive a Wi-Fi drop) | ⏳ Planejado |
| 6 | **Mosaico** (painéis por FOV, overlap, rotação) | ⏳ Planejado |

## 🛠 Requisitos

- **Hardware:** Raspberry Pi 5 (4-8 GB) com Astroberry Server
- **Equipamento suportado:** OnStepX (LX200), Canon DSLR (gphoto), GPSD, SkySafari
- **Rede:** Hotspot `astroberry` (10.42.0.1/24) — sem internet no campo
- **Navegador:** Chrome/Edge/Firefox/Safari móvel com suporte a PWA + Service Worker

## 🚀 Instalação (um comando)

```bash
git clone https://github.com/SEU_USUARIO/astro-pwa.git ~/astro-pwa
cd ~/astro-pwa
./install.sh
```

> **Opções:** `--with-indices` baixa índices astrometry.net; `--skip-caddy-check` pula validação do Caddy.

### O que o instalador faz

1. Checa pré-requisitos (Astroberry/Debian, internet, espaço em disco)
2. Backup leve de `/etc/caddy/Caddyfile.astroberry` e perfis INDI
3. Instala dependências: `qt6-tools-dev-tools git jq xvfb python3-venv python3-pip`
4. Cria venv Python + instala `fastapi uvicorn python-indi-client astropy numpy pillow watchdog`
5. Adiciona **drop-in Caddy** `/etc/caddy/astro-pwa.conf` (rota `/pwa/*` → FastAPI `:8765`)
6. Cria services systemd **user**: `kstars-ekos` (Xvfb + KStars/Ekos) e `astro-pwa-backend` (FastAPI `:8765`)
7. Habilita `loginctl enable-linger astroberry` para rodar sem login
8. Opcional (`--with-indices`): baixa índices astrometry.net

## 🔐 HTTPS e Service Worker (importante!)

A PWA exige **HTTPS válido**. O Caddy usa certificado auto-assinado (`tls internal`) para `astroberry.local` e `10.42.0.1`.

### Instalar a CA raiz no celular (Android/iOS)

1. No Pi: `cat ~/.local/share/caddy/pki/authorities/local/root.crt`
2. Copie o conteúdo (incluindo `-----BEGIN CERTIFICATE-----` ... `-----END CERTIFICATE-----`)
3. No celular: salve como `caddy-root.crt` → abra → "Instalar certificado" → "Wi-Fi" ou "VPN e apps" → nomeie "Astroberry CA"
4. Confirme no navegador: `https://astroberry.local/pwa/` deve abrir sem aviso

> **Dica:** se usar `astroberry.local` não resolver no celular, use `https://10.42.0.1/pwa/` (mesmo certificado).

## 📱 Uso

1. Conecte no hotspot `astroberry` (senha definida no Astroberry)
2. Abra `https://astroberry.local/pwa/` no navegador do celular
3. Toque em "Instalar app" (ou menu ⋮ → "Adicionar à tela inicial")
4. Funciona **offline** após primeira carga (Service Worker)

## 🔧 Atualização

```bash
cd ~/astro-pwa
git pull
./install.sh   # idempotente — só aplica o que mudou
```

## 🗑 Desinstalação

```bash
cd ~/astro-pwa
./uninstall.sh
```

Remove services, drop-in Caddy, venv e arquivos do projeto. **Não toca no Astroberry original.** Backups ficam em `~/astro-pwa/backups/`.

## 📁 Estrutura do Projeto

```
astro-pwa/
├── backend/           # FastAPI + WebSocket + hardware abstraction
├── frontend/          # PWA (HTML/CSS/JS, service-worker, manifest)
├── systemd/           # .service files (user)
├── caddy/             # astro-pwa.conf (drop-in)
├── profiles/          # perfis INDI (sem segredos)
├── install.sh         # instalador idempotente
├── uninstall.sh       # desinstalador limpo
├── status.sh          # diagnóstico rápido
├── CONTEXTO.md        # memória do projeto
├── relatorio-fase1.md # investigação inicial
├── .gitignore
└── README.md
```

## 🤝 Contribuindo

1. Fork → branch `feature/nome` → PR
2. Commits pequenos, mensagens claras
3. `install.sh` idempotente — teste antes de enviar
4. Segredos nunca no repo (`.gitignore` já cobre)

## 📄 Licença

**MIT** — livre para uso pessoal/comercial. Ao tornar público, mantenha atribuição.

## 🙏 Créditos

- [Astroberry Server](https://astroberry.io/) — base do sistema
- [KStars/Ekos](https://kstars.kde.org/) — motor de captura/montagem
- [INDI](https://www.indilib.org/) — drivers de equipamento
- [d3-celestial](https://github.com/ofrohn/d3-celestial) — planetário (dados locais)
- [Caddy](https://caddyserver.com/) — reverse proxy + HTTPS automático

---

**Desenvolvido para astrofotografia de campo — sem internet, sem nuvem, sem dor de cabeça.**
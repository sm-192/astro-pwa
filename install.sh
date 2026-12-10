#!/usr/bin/env bash
# install.sh — Instalação idempotente do Astroberry PWA
# Uso: ./install.sh [--with-indices] [--skip-caddy-check]
# Requisitos: Astroberry/Debian, internet, 2 GB livres, usuário astroberry com sudo

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_FILE="/tmp/astro-pwa-install-$(date +%Y%m%d-%H%M%S).log"

WITH_INDICES=false
SKIP_CADDY_CHECK=false
POWER_ONLY=false
WITH_POWER_CONTROL=false

for arg in "$@"; do
    case $arg in
        --with-indices) WITH_INDICES=true ;;
        --skip-caddy-check) SKIP_CADDY_CHECK=true ;;
        --power-only) POWER_ONLY=true ;;
        --with-power-control) WITH_POWER_CONTROL=true ;;
        *) echo "Opção desconhecida: $arg" >&2; exit 1 ;;
    esac
done

if [[ $POWER_ONLY == true ]]; then
    exec bash "$SCRIPT_DIR/deploy/install-power.sh"
fi

log() { echo "[$(date '+%H:%M:%S')] $*" | tee -a "$LOG_FILE"; }
die() { log "ERRO: $*"; exit 1; }

# ──────────────────────────────────────────────────────────────
# Verificações iniciais
# ──────────────────────────────────────────────────────────────
log "=== Astroberry PWA — Instalação ==="

[[ $EUID -eq 0 ]] && die "Não rode como root. Use seu usuário (astroberry) com sudo."

if ! grep -qi astroberry /etc/os-release 2>/dev/null && ! grep -qi debian /etc/os-release 2>/dev/null; then
    die "SO não reconhecido. Precisa Astroberry Server (base Debian)."
fi

AVAIL_DISK=$(df / | awk 'NR==2 {print $4}')
if [[ $AVAIL_DISK -lt 2000000 ]]; then
    die "Espaço em disco insuficiente (< 2 GB livres)."
fi

if ! ping -c 1 -W 2 deb.debian.org >/dev/null 2>&1; then
    die "Sem internet. Necessário para instalar pacotes."
fi

log "Pré-requisitos OK."

# ──────────────────────────────────────────────────────────────
# Backup leve de configs que vamos alterar
# ──────────────────────────────────────────────────────────────
BACKUP_DIR="/home/astroberry/astro-pwa/backups/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP_DIR"
log "Backup em $BACKUP_DIR"

for f in /etc/caddy/Caddyfile.astroberry /home/astroberry/.indi/profiles.db; do
    [[ -f $f ]] && cp -a "$f" "$BACKUP_DIR/"
done

for svc in kstars-ekos astro-pwa-backend; do
    [[ -f "/etc/systemd/user/$svc.service" ]] && cp -a "/etc/systemd/user/$svc.service" "$BACKUP_DIR/"
done

log "Backup concluído. Para reverter: restore de $BACKUP_DIR"

# ──────────────────────────────────────────────────────────────
# Pacotes base
# ──────────────────────────────────────────────────────────────
log "Instalando pacotes base..."
sudo apt-get update
sudo apt-get install -y \
    qt6-tools-dev-tools git jq xvfb \
    python3-venv python3-pip python3-dev python3-indi-client \
    curl wget ca-certificates \
    2>&1 | tee -a "$LOG_FILE"

# ──────────────────────────────────────────────────────────────
# Diretórios do projeto
# ──────────────────────────────────────────────────────────────
PROJECT_DIR="/home/astroberry/astro-pwa"
mkdir -p "$PROJECT_DIR"/{backend,frontend,systemd,caddy,profiles}

# ──────────────────────────────────────────────────────────────
# Python venv + dependências
# ──────────────────────────────────────────────────────────────
log "Criando venv Python..."
python3 -m venv "$PROJECT_DIR/.venv"
"$PROJECT_DIR/.venv/bin/pip" install --upgrade pip
"$PROJECT_DIR/.venv/bin/pip" install \
    fastapi uvicorn[standard] \
    astropy numpy pillow watchdog \
    2>&1 | tee -a "$LOG_FILE"

# python-indi-client vem do apt (python3-indi-client) — disponível system-wide
# O venv precisa acessar pacotes do sistema → criar com --system-site-packages
# Recriar venv se já existir sem a flag
if [[ ! -f "$PROJECT_DIR/.venv/pyvenv.cfg" ]] || ! grep -q "include-system-site-packages = true" "$PROJECT_DIR/.venv/pyvenv.cfg"; then
    log "Recriando venv com --system-site-packages para acessar python3-indi-client..."
    rm -rf "$PROJECT_DIR/.venv"
    python3 -m venv "$PROJECT_DIR/.venv" --system-site-packages
    "$PROJECT_DIR/.venv/bin/pip" install --upgrade pip
    "$PROJECT_DIR/.venv/bin/pip" install \
        fastapi uvicorn[standard] \
        astropy numpy pillow watchdog \
        2>&1 | tee -a "$LOG_FILE"
fi

# ──────────────────────────────────────────────────────────────
# Caddy: drop-in para rota /pwa/*
# ──────────────────────────────────────────────────────────────
CADDY_DROPIN="/etc/caddy/astro-pwa.conf"
log "Configurando Caddy drop-in em $CADDY_DROPIN"

sudo tee "$CADDY_DROPIN" >/dev/null <<'CADDYEOF'
# Astroberry PWA — drop-in (não edite Caddyfile.astroberry)
handle_path /pwa/* {
    reverse_proxy localhost:8765
}
CADDYEOF

if [[ $SKIP_CADDY_CHECK == false ]]; then
    log "Validando configuração do Caddy..."
    caddy validate --config /etc/caddy/Caddyfile 2>&1 | tee -a "$LOG_FILE"
    log "Recarregando Caddy..."
    sudo systemctl reload caddy 2>&1 | tee -a "$LOG_FILE"
fi

# ──────────────────────────────────────────────────────────────
# systemd user services
# ──────────────────────────────────────────────────────────────
log "Instalando services systemd (user)..."

# kstars-ekos.service
sudo tee /etc/systemd/user/kstars-ekos.service >/dev/null <<'SVC_EOF'
[Unit]
Description=KStars/Ekos headless (Xvfb)
After=graphical-session.target network-online.target
Wants=network-online.target

[Service]
Type=simple
Environment=DISPLAY=:99
ExecStartPre=/usr/bin/xvfb-run -a -s "-screen 0 1024x768x24" /bin/true
ExecStart=/usr/bin/xvfb-run -a -s "-screen 0 1024x768x24" /usr/bin/kstars
Restart=on-failure
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=default.target
SVC_EOF

# astro-pwa-backend.service
sudo tee /etc/systemd/user/astro-pwa-backend.service >/dev/null <<'SVC_EOF'
[Unit]
Description=Astroberry PWA Backend (FastAPI)
After=network-online.target kstars-ekos.service
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/home/astroberry/astro-pwa
Environment=PATH=/home/astroberry/astro-pwa/.venv/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=/home/astroberry/astro-pwa/.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8765
Restart=on-failure
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=default.target
SVC_EOF

# Habilitar linger para user services rodarem sem login
log "Habilitando loginctl enable-linger astroberry..."
loginctl enable-linger astroberry

# Recarregar e iniciar
systemctl --user daemon-reload
systemctl --user enable kstars-ekos.service astro-pwa-backend.service
systemctl --user start kstars-ekos.service
# backend só sobe depois que o Ekos estiver pronto (Etapa 1)

# ──────────────────────────────────────────────────────────────
# Perfis INDI (simuladores + OnstepX)
# ──────────────────────────────────────────────────────────────
log "Configurando perfis INDI..."
# O perfil Simulators já existe com equipamento real
# OnstepX é perfil alternativo — criar se não existir
curl -s -X POST http://localhost:8624/api/profiles/OnstepX 2>/dev/null || true

# ──────────────────────────────────────────────────────────────
# Índices astrometry.net / banco ASTAP (opcional)
# ──────────────────────────────────────────────────────────────
if [[ $WITH_INDICES == true ]]; then
    log "Baixando índices astrometry.net (pode demorar)..."
    sudo apt-get install -y astrometry-data-tycho2 astrometry-data-2mass 2>&1 | tee -a "$LOG_FILE"
    # ASTAP: bancos precisam ser baixados/criados manualmente (ver README)
    log "ASTAP: bancos estelares não empacotados — ver README para download."
fi

# ──────────────────────────────────────────────────────────────
# Verificação final
# ──────────────────────────────────────────────────────────────
log "=== Verificação final ==="
"$PROJECT_DIR/status.sh"

log "Instalação concluída. Log em $LOG_FILE"
log "Próximo: Etapa 1 — implementar backend FastAPI + frontend PWA em $PROJECT_DIR"

# Optional isolated power component; do not replace the deployed PWA bridge.
if [[ $WITH_POWER_CONTROL == true ]]; then
    bash "$SCRIPT_DIR/deploy/install-power.sh"
fi

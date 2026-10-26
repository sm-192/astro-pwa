#!/usr/bin/env bash
# uninstall.sh — Remove o que o install.sh fez, sem tocar no Astroberry original

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="/home/astroberry/astro-pwa"

log() { echo "[$(date '+%H:%M:%S')] $*"; }
confirm() { read -rp "$1 [s/N] " r; [[ $r =~ ^[Ss]$ ]]; }

log "=== Astroberry PWA — Desinstalação ==="

confirm "Isso vai remover services, configs Caddy, venv e arquivos do projeto. Continuar?" || exit 1

# ──────────────────────────────────────────────────────────────
# Parar e desabilitar services
# ──────────────────────────────────────────────────────────────
log "Parando services..."
systemctl --user stop kstars-ekos.service astro-pwa-backend.service 2>/dev/null || true
systemctl --user disable kstars-ekos.service astro-pwa-backend.service 2>/dev/null || true

# ──────────────────────────────────────────────────────────────
# Remover services systemd user
# ──────────────────────────────────────────────────────────────
log "Removendo services systemd..."
sudo rm -f /etc/systemd/user/kstars-ekos.service /etc/systemd/user/astro-pwa-backend.service
systemctl --user daemon-reload

# ──────────────────────────────────────────────────────────────
# Remover drop-in Caddy
# ──────────────────────────────────────────────────────────────
log "Removendo drop-in Caddy..."
sudo rm -f /etc/caddy/astro-pwa.conf
sudo caddy validate --config /etc/caddy/Caddyfile 2>/dev/null && sudo systemctl reload caddy

# ──────────────────────────────────────────────────────────────
# Remover venv e arquivos do projeto (exceto backups, CONTEXTO.md, status.sh, relatório, .git)
# ──────────────────────────────────────────────────────────────
log "Removendo venv e arquivos gerados..."
rm -rf "/home/astroberry/astro-pwa/.venv"
rm -rf "/home/astroberry/astro-pwa/backend"
rm -rf "/home/astroberry/astro-pwa/frontend"
rm -rf "/home/astroberry/astro-pwa/systemd"
rm -rf "/home/astroberry/astro-pwa/caddy"
rm -rf "/home/astroberry/astro-pwa/profiles"

# ──────────────────────────────────────────────────────────────
# Desabilitar linger
# ──────────────────────────────────────────────────────────────
loginctl disable-linger astroberry 2>/dev/null || true

# ──────────────────────────────────────────────────────────────
# Opcional: remover pacotes instalados pelo install.sh
# ──────────────────────────────────────────────────────────────
if confirm "Remover pacotes instalados (qt6-tools-dev-tools, git, jq, xvfb, python3-venv, python3-pip, python3-dev)?"; then
    sudo apt-get autoremove -y qt6-tools-dev-tools git jq xvfb python3-venv python3-pip python3-dev
fi

log "Desinstalação concluída. Backups em ~/astro-pwa/backups/ mantidos."
log "Para remover tudo inclusive backups e repo git: rm -rf ~/astro-pwa"
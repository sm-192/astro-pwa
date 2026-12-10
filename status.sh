#!/usr/bin/env bash
# status.sh - Mostra estado dos servicos, KStars/Ekos, PWA, disco e temperatura

set -euo pipefail

echo "=== ASTROBERRY PWA -- STATUS ==="
echo "Data: $(date)"
echo

echo "--- Servicos systemd ---"
for svc in astroberry-indiwebmanager astroberry-manager astroberry-websockify astroberry-desktop-vnc astroberry-desktop-web; do
    if systemctl is-active --quiet "$svc"; then
        echo "  OK $svc"
    else
        echo "  ERRO $svc"
    fi
done

if pgrep -x caddy >/dev/null; then
    PID=$(pgrep -x caddy)
    echo "  OK caddy (pid $PID)"
else
    echo "  ERRO caddy"
fi

echo
echo "--- INDI Web Manager (porta 8624) ---"
STATUS_JSON=$(curl -s http://localhost:8624/api/server/status 2>/dev/null)
if [ -n "$STATUS_JSON" ]; then
    ACTIVE_PROFILE=$(echo "$STATUS_JSON" | jq -r ".[0].active_profile")
    INDI_STATUS=$(echo "$STATUS_JSON" | jq -r ".[0].status")
    echo "  Perfil ativo: $ACTIVE_PROFILE  INDI: $INDI_STATUS"
else
    echo "  ERRO INDI Web Manager nao responde"
fi

echo
echo "--- KStars/Ekos D-Bus (session bus) ---"
if qdbus6 --session 2>/dev/null | grep -q "org.kde.kstars"; then
    echo "  OK org.kde.kstars registrado"
    qdbus6 --session org.kde.kstars /KStars/Ekos org.freedesktop.DBus.Properties.GetAll org.kde.kstars.Ekos 2>/dev/null | grep -E "ekosStatus|indiStatus|ekosLiveStatus" | sed "s/^/    /"
else
    echo "  ERRO org.kde.kstars NAO registrado (KStars nao esta rodando)"
fi

echo
echo "--- Rota PWA (FastAPI :8765) ---"
if curl -s -f http://localhost:8765/health 2>/dev/null | grep -q ok; then
    echo "  OK PWA backend responde"
else
    echo "  PAUSADO PWA backend nao iniciado (etapa 1)"
fi

echo
echo "--- Disco ---"
df -h / | awk 'NR==2 {printf "  Raiz: %s usados de %s (%s)\n", $3, $2, $5}'

echo
echo "--- Memoria ---"
free -h | awk 'NR==2 {printf "  RAM: %s usados de %s\n", $3, $2}'

echo
echo "--- Temperatura CPU ---"
if command -v vcgencmd >/dev/null; then
    vcgencmd measure_temp | sed "s/^/  /"
else
    cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null | awk '{printf "  %.1f C\n", $1/1000}' || echo "  indisponivel"
fi

echo
echo "--- IP Hotspot ---"
ip -4 addr show wlan0 2>/dev/null | grep -oP "inet \K[\d.]+" | head -1 | sed "s/^/  wlan0: /" || echo "  wlan0: nao encontrado"

echo
echo "--- Astroberry Power Control ---"
if systemctl is-active --quiet astro-power.service; then
    echo "  OK astro-power.service"
    python3 "$(dirname "$0")/integration/astro_power.py" status || echo "  Telemetria de energia indisponivel"
else
    echo "  OPCIONAL astro-power.service ausente/inativo"
fi

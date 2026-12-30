#!/bin/bash
# Instala (o actualiza) el servidor de Mi Agenda. Se corre en el droplet como root:
#   bash /var/www/astro_repo/servidor/instalar_agenda.sh
# No toca el heatmap ni los bots. En Caddy agrega una sola línea al bloque de astroromi.
set -euo pipefail
ORIGEN="$(cd "$(dirname "$0")" && pwd)"
CADDY=/etc/caddy/Caddyfile
grep -q 'root \* /var/www/astro_repo/web' "$CADDY" || { echo "No encuentro el bloque de astroromi en $CADDY. No cambié nada."; exit 1; }
if ! systemctl is-active -q astro-agenda && ss -ltn | grep -q ':8791 '; then echo "El puerto 8791 está ocupado. No cambié nada."; exit 1; fi

id agenda >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin agenda
install -d -m 755 /opt/astro-agenda
install -m 644 "$ORIGEN/astro_server.py" /opt/astro-agenda/astro_server.py
install -d -m 700 -o agenda -g agenda /var/lib/astro-agenda
cat > /etc/systemd/system/astro-agenda.service <<'UNIDAD'
[Unit]
Description=Mi Agenda (cuentas, sincronizacion y avisos)
After=network-online.target

[Service]
User=agenda
ExecStart=/usr/bin/python3 /opt/astro-agenda/astro_server.py
Restart=always
RestartSec=5
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
ReadWritePaths=/var/lib/astro-agenda

[Install]
WantedBy=multi-user.target
UNIDAD
como_agenda() { runuser -u agenda -- python3 /opt/astro-agenda/astro_server.py "$@"; }

if [ ! -f /var/lib/astro-agenda/usuarios.json ]; then echo "--- Creá tu usuario ---"; como_agenda crear-usuario; fi
if [ ! -f /var/lib/astro-agenda/pushover.json ]; then echo "--- Avisos al celu ---"; como_agenda pushover || echo "Pushover no respondió; se puede repetir corriendo este instalador."; fi

systemctl daemon-reload
systemctl enable -q astro-agenda
systemctl restart astro-agenda

if ! grep -q '127.0.0.1:8791' "$CADDY"; then
  cp "$CADDY" "$CADDY.antes-agenda"
  sed -i '/root \* \/var\/www\/astro_repo\/web/a \    reverse_proxy /api/* 127.0.0.1:8791' "$CADDY"
  if caddy validate --config "$CADDY" --adapter caddyfile >/dev/null 2>&1; then
    systemctl reload caddy
  else
    cp "$CADDY.antes-agenda" "$CADDY"; echo "Caddy no aceptó el cambio; quedó como estaba."; exit 1
  fi
fi
sleep 2
curl -fsS http://127.0.0.1:8791/api/estado && echo && echo LISTO

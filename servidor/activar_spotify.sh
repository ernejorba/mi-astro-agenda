#!/bin/bash
# Permite que Mi Astro Agenda muestre el reproductor de Spotify dentro de la página.
# Cambia SOLO la política de seguridad del bloque de astroromi. No toca el heatmap ni los bots.
# Se corre una vez en la consola del servidor:  bash /var/www/astro_repo/servidor/activar_spotify.sh
set -e
CADDY=/etc/caddy/Caddyfile
BLOQUE='/^astroromi\.duckdns\.org[[:space:]]*{/,/^}/'
[ -n "$(sed -n "$BLOQUE p" "$CADDY")" ] || { echo "No encuentro el bloque de astroromi. No cambié nada."; exit 1; }
if sed -n "$BLOQUE p" "$CADDY" | grep -q 'open.spotify.com'; then echo "Ya estaba activado."; exit 0; fi
cp "$CADDY" "$CADDY.antes-spotify"
sed -i "$BLOQUE s#; object-src 'none'#; frame-src https://open.spotify.com; object-src 'none'#" "$CADDY"
if ! sed -n "$BLOQUE p" "$CADDY" | grep -q 'open.spotify.com'; then cp "$CADDY.antes-spotify" "$CADDY"; echo "No encontré la línea de seguridad. No cambié nada."; exit 1; fi
if caddy validate --config "$CADDY" --adapter caddyfile >/dev/null 2>&1 && systemctl reload caddy; then
  echo "LISTO. Probá https://astroromi.duckdns.org/spotify-prueba.html"
else
  cp "$CADDY.antes-spotify" "$CADDY"; systemctl reload caddy
  echo "Algo falló: dejé todo como estaba."; exit 1
fi

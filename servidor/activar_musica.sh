#!/bin/bash
# Permite que Mi Astro Agenda reproduzca las muestras de música (30 s) del catálogo de Apple.
# Cambia SOLO la política de seguridad del bloque de astroromi. No toca el heatmap ni los bots.
# Se corre una vez en la consola del servidor:  bash /var/www/astro_repo/servidor/activar_musica.sh
set -e
CADDY=/etc/caddy/Caddyfile
BLOQUE='/^astroromi\.duckdns\.org[[:space:]]*{/,/^}/'
[ -n "$(sed -n "$BLOQUE p" "$CADDY")" ] || { echo "No encuentro el bloque de astroromi. No cambié nada."; exit 1; }
if sed -n "$BLOQUE p" "$CADDY" | grep -q 'itunes.apple.com'; then echo "Ya estaba activado."; exit 0; fi
cp "$CADDY" "$CADDY.antes-musica"
sed -i "$BLOQUE s#; object-src 'none'#; connect-src 'self' https://itunes.apple.com; media-src https://*.itunes.apple.com; object-src 'none'#" "$CADDY"
if ! sed -n "$BLOQUE p" "$CADDY" | grep -q 'itunes.apple.com'; then cp "$CADDY.antes-musica" "$CADDY"; echo "No encontré la línea de seguridad. No cambié nada."; exit 1; fi
if caddy validate --config "$CADDY" --adapter caddyfile >/dev/null 2>&1 && systemctl reload caddy; then
  echo "LISTO. Recargá la app y probá la música."
else
  cp "$CADDY.antes-musica" "$CADDY"; systemctl reload caddy
  echo "Algo falló: dejé todo como estaba."; exit 1
fi

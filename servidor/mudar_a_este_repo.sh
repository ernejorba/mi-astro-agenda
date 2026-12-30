#!/bin/bash
# Pasa astroromi.duckdns.org a servirse desde este repositorio (mi-astro-agenda).
# Se corre UNA vez en la consola del servidor, después de clonar:
#   git clone https://github.com/ernejorba/mi-astro-agenda /var/www/astro_repo
#   bash /var/www/astro_repo/servidor/mudar_a_este_repo.sh
# Solo cambia el bloque de astroromi del Caddyfile. No toca el heatmap ni los bots.
# Si la web no queda andando, vuelve todo como estaba.
set -u
REPO=/var/www/astro_repo
CADDY=/etc/caddy/Caddyfile
[ -f "$REPO/web/index.html" ] || { echo "No encuentro $REPO/web/index.html. Cloná el repositorio primero. No cambié nada."; exit 1; }
grep -q 'root \* /var/www/heatmap_repo/astro_web' "$CADDY" || { echo "No encuentro la línea vieja de astroromi en el Caddyfile (¿ya estaba cambiado?). No cambié nada."; exit 1; }

cp "$CADDY" "$CADDY.antes-astro-repo"
sed -i 's#root \* /var/www/heatmap_repo/astro_web#root * /var/www/astro_repo/web#' "$CADDY"
if ! caddy validate --config "$CADDY" --adapter caddyfile >/dev/null 2>&1; then
  cp "$CADDY.antes-astro-repo" "$CADDY"; echo "Caddy no aceptó el cambio; quedó como estaba."; exit 1
fi
systemctl reload caddy; sleep 3
if ! curl -fsS https://astroromi.duckdns.org/ | grep -q 'appVer'; then
  cp "$CADDY.antes-astro-repo" "$CADDY"; systemctl reload caddy
  echo "La web no respondió bien con el cambio; volví al Caddyfile anterior."; exit 1
fi

# Actualización automática cada minuto (como el heatmap)
echo '* * * * * root git -C /var/www/astro_repo pull -q --ff-only >/dev/null 2>&1' > /etc/cron.d/astro-repo
chmod 644 /etc/cron.d/astro-repo
echo "Listo: astroromi.duckdns.org ahora sale de mi-astro-agenda y se actualiza sola cada minuto."
echo "Versión publicada: $(grep -o 'Versión [0-9]*' $REPO/web/index.html | head -1)"

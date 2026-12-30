# Mi Astro Agenda · By Romi Coronel

Agenda con astrología. La pantalla principal es la agenda del día (con «El cielo del día», la música y el reloj astrológico) y hay secciones: Astrología (Hoy y carta, Astro-contactos, Calendario, Reloj en vivo, Historial), Mis proyectos, Mi visión y propósito, Mi bitácora de Alma y Mi rincón de ideas.

## Quién trabaja acá
- Dueño: Erne (`ernejorba`). También trabaja su ayudante. Ninguno programa: explicar los pasos simples y concretos, en español rioplatense, con respuestas cortas.
- Pedir confirmación antes de tocar el servidor.

## Dónde vive y cómo se publica
- En vivo: **https://astroromi.duckdns.org**. Todo el sitio es la carpeta `web/`.
- Publicar = commit + `git push origin main`. El servidor baja el repositorio solo cada minuto (`/var/www/astro_repo`, cron `/etc/cron.d/astro-repo`). Esperar ~1 min y comprobar que la página muestre la versión nueva.
- **Cada cambio sube el número de versión**: `Versión N · dd/mm/aaaa` en `web/index.html` (elemento `appVer`). Así se ve en la app si ya se actualizó.
- El repositorio es público: **nunca** poner claves, contraseñas ni datos personales de nadie.

## Trabajan dos personas a la vez (Erne y su ayudante)
Los cambios de las dos valen igual y se suman. Para que no se pisen:
1. **Antes de empezar cualquier cambio**: `git pull --rebase origin main` (traer lo último que subió la otra persona).
2. Hacer el cambio y probarlo.
3. **Justo antes de subir**: otra vez `git pull --rebase origin main`. Recién ahí poner la versión: **la última versión que haya en `web/index.html` + 1** (si la otra persona subió una versión mientras tanto, la tuya es la siguiente) y agregar su línea en `HISTORIA.md`.
4. Subir (`git push origin main`). Si GitHub lo rechaza porque hay algo nuevo, repetir el paso 3.
5. Si el pull marca un **conflicto** (las dos tocaron las mismas líneas): conservar **los dos** cambios, combinándolos; nunca borrar lo de la otra persona sin preguntar. Si no se pueden combinar, preguntar al usuario antes de elegir.
6. Cambios grandes (rediseños, sacar secciones, cambiar cómo se guardan los datos): avisar en `HISTORIA.md` qué se cambió y por qué, así la otra persona lo ve.

## Reglas del código
- `web/index.html` tiene todo (HTML, CSS y JS en un archivo). Es grande: buscar con grep y leer solo la parte necesaria.
- **6 idiomas**: todo texto nuevo de pantalla va con `T('…')` y su fila en `web/idiomas-ui.js` (`[es, en, fr, pt, it, de]`). Las interpretaciones astrológicas están en `web/idioma-xx.js`.
- Los datos se guardan en el navegador (`localStorage`, claves `astro-dominante:…`). Hay código de sincronización listo (`listas()`, `aplicar()`, `servidor/astro_server.py`) pero **el servidor de la agenda NO está instalado**: los datos son privados de cada persona, también frente al administrador, y no se instala `servidor/instalar_agenda.sh` hasta cifrar los datos en el navegador.
- Probar antes de publicar: que el JavaScript no tenga errores de sintaxis (`node --check` sobre el script grande y sobre `idiomas-ui.js`) y mirar la página en tamaño compu, tablet (768 px) y celular (375 px).
- Estética: fondo claro, letras de título serif; en tablets y celulares los botones principales van parejos (3 por renglón; 2 en ≤ 520 px).

## Scripts del servidor (`servidor/`, se corren en la consola del droplet de DigitalOcean)
- `mudar_a_este_repo.sh`: paso único que hizo que astroromi sirva este repositorio.
- `activar_musica.sh` / `activar_spotify.sh`: permisos de la política de seguridad para la música.
- `instalar_agenda.sh` + `astro_server.py`: cuentas y sincronización. **No instalar todavía** (ver arriba).

## Historia
Detalle de cada versión en `HISTORIA.md`. Al terminar un cambio, agregar ahí una línea con la versión, la fecha y qué cambió.

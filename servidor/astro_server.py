#!/usr/bin/env python3
"""Servidor de Mi Agenda (astroromi): cuentas, sincronización y avisos por Pushover.
Solo biblioteca estándar. Escucha en 127.0.0.1; Caddy le pasa /api/*.

  python3 astro_server.py                 arranca el servidor
  python3 astro_server.py crear-usuario   crea o cambia la clave de un usuario
  python3 astro_server.py pushover        guarda las claves para los avisos
"""
import datetime as dt, getpass, hashlib, hmac, json, os, re, secrets, sys, threading, time
import urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo

DIR = os.environ.get("AGENDA_DIR", "/var/lib/astro-agenda")
PUERTO = int(os.environ.get("AGENDA_PUERTO", "8791"))
ZONA = ZoneInfo("America/Argentina/Cordoba")
VUELTAS = 600_000
DIAS_SESION = 90
MAX_CUERPO = 4_000_000
MAX_REGISTROS = 30_000
COLECCIONES = {"agenda", "tareas", "contactos", "personas", "proyectos", "vision", "bitacora", "ideas"}
ID = re.compile(r"^[A-Za-z0-9]{1,40}$")
USUARIO = re.compile(r"^[a-z0-9_.-]{2,30}$")
candado = threading.RLock()
fallos = {}  # clave -> [horas de los intentos fallidos]


def ruta(nombre):
    return os.path.join(DIR, nombre)


def leer(nombre, vacio):
    try:
        with open(ruta(nombre), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return vacio


def escribir(nombre, dato):
    tmp = ruta(nombre + ".tmp")
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(dato, f, ensure_ascii=False)
    os.replace(tmp, ruta(nombre))


def hash_clave(clave, sal):
    return hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), VUELTAS).hex()


def crear_usuario(usuario, clave):
    with candado:
        usuarios = leer("usuarios.json", {})
        sal = secrets.token_hex(16)
        usuarios[usuario] = {"sal": sal, "hash": hash_clave(clave, sal)}
        escribir("usuarios.json", usuarios)
        sesiones = {t: s for t, s in leer("sesiones.json", {}).items() if s["u"] != usuario}
        escribir("sesiones.json", sesiones)


def bloqueado(claves, ahora):
    for c in claves:
        fallos[c] = [t for t in fallos.get(c, []) if ahora - t < 900]
    return any(len(fallos[c]) >= (5 if c.startswith("u:") else 15) for c in claves)


def entrar(usuario, clave, ip):
    ahora = time.time()
    claves = ["u:" + usuario, "ip:" + ip]
    with candado:
        if bloqueado(claves, ahora):
            return 429, {"error": "Demasiados intentos. Probá en 15 minutos."}
        u = leer("usuarios.json", {}).get(usuario)
        calculado = hash_clave(clave, u["sal"] if u else "00" * 16)
        if not u or not hmac.compare_digest(calculado, u["hash"]):
            for c in claves:
                fallos[c].append(ahora)
            return 403, {"error": "Usuario o contraseña incorrectos."}
        for c in claves:
            fallos.pop(c, None)
        token = secrets.token_urlsafe(32)
        sesiones = {t: s for t, s in leer("sesiones.json", {}).items() if s["vence"] > ahora}
        sesiones[hashlib.sha256(token.encode()).hexdigest()] = {"u": usuario, "vence": ahora + DIAS_SESION * 86400}
        escribir("sesiones.json", sesiones)
        return 200, {"token": token, "usuario": usuario}


def de_quien(token):
    s = leer("sesiones.json", {}).get(hashlib.sha256(token.encode()).hexdigest())
    return s["u"] if s and s["vence"] > time.time() else None


def mezclar(usuario, nuevos, ahora_ms=None):
    """Gana la versión más nueva de cada registro. v = None significa borrado."""
    ahora_ms = ahora_ms or int(time.time() * 1000)
    nombre = "datos-%s.json" % usuario
    with candado:
        datos = leer(nombre, {})
        cambio = False
        for r in nuevos:
            if not (isinstance(r, dict) and r.get("k") in COLECCIONES and isinstance(r.get("id"), str)
                    and ID.match(r["id"]) and isinstance(r.get("u"), int)
                    and (r.get("v") is None or isinstance(r["v"], dict))):
                continue
            clave = r["k"] + ":" + r["id"]
            u = min(r["u"], ahora_ms + 60_000)  # un reloj adelantado no gana para siempre
            viejo = datos.get(clave)
            if viejo is None and len(datos) >= MAX_REGISTROS:
                continue
            if viejo is None or u > viejo["u"]:
                datos[clave] = {"k": r["k"], "id": r["id"], "u": u, "v": r.get("v")}
                cambio = True
        if cambio:
            copia = "copia-%s-%s.json" % (usuario, dt.date.today())
            if os.path.exists(ruta(nombre)) and not os.path.exists(ruta(copia)):
                escribir(copia, leer(nombre, {}))
                viejas = sorted(f for f in os.listdir(DIR) if f.startswith("copia-%s-2" % usuario))
                for f in viejas[:-14]:
                    os.remove(ruta(f))
            escribir(nombre, datos)
        return list(datos.values())


# ---------- Avisos ----------
def toca(n, dia):
    """Misma regla de repetición que la web (función toca de index.html)."""
    iso = dia.isoformat()
    ini = n.get("dia", "")
    if iso < ini or (n.get("hasta") and iso > n["hasta"]) or iso in (n.get("salta") or []):
        return False
    rep = n.get("rep")
    if not rep:
        return iso == ini
    if rep == "d":
        return True
    if rep == "s":
        return dia.weekday() == dt.date.fromisoformat(ini).weekday()
    if rep == "m":
        return iso[8:] == ini[8:]
    return iso[5:] == ini[5:]


def avisos_pendientes(registros, ahora, enviados):
    """Devuelve [(clave, titulo, texto)] de las citas cuyo aviso venció hace menos de 15 minutos."""
    salen = []
    for r in registros:
        n = r.get("v")
        if r.get("k") != "agenda" or not n or n.get("aviso") in (None, ""):
            continue
        try:
            antes = dt.timedelta(minutes=int(n["aviso"]))
            hora = dt.time.fromisoformat(n.get("hora") or "09:00")
            for d in range(-1, 9):
                dia = ahora.date() + dt.timedelta(days=d)
                if not toca(n, dia):
                    continue
                cita = dt.datetime.combine(dia, hora, ahora.tzinfo)
                atraso = ahora - (cita - antes)
                clave = "%s|%s|%s|%s" % (r["id"], dia, n.get("hora"), n["aviso"])
                if dt.timedelta(0) <= atraso < dt.timedelta(minutes=15) and clave not in enviados:
                    texto = "%s %s" % (dia.strftime("%d/%m"), n.get("hora") or "(todo el día)")
                    if n.get("lugar"):
                        texto += " · " + str(n["lugar"])
                    salen.append((clave, str(n.get("titulo") or "Cita"), texto))
        except (ValueError, TypeError):
            continue
    return salen


def mandar_pushover(cfg, titulo, texto):
    cuerpo = urllib.parse.urlencode({"token": cfg["token"], "user": cfg["user"], "title": titulo[:200], "message": texto[:900]})
    urllib.request.urlopen("https://api.pushover.net/1/messages.json", cuerpo.encode(), timeout=15).read()


def hilo_avisos():
    while True:
        try:
            cfg = leer("pushover.json", None)
            if cfg:
                enviados = leer("enviados.json", {})
                datos = leer("datos-%s.json" % cfg["usuario"], {})
                for clave, titulo, texto in avisos_pendientes(datos.values(), dt.datetime.now(ZONA), enviados):
                    mandar_pushover(cfg, titulo, texto)
                    enviados[clave] = time.time()
                    escribir("enviados.json", {k: t for k, t in enviados.items() if time.time() - t < 30 * 86400})
        except Exception as e:  # un aviso que falla no tira el servidor
            print("avisos:", type(e).__name__, e, flush=True)
        time.sleep(30)


# ---------- HTTP ----------
class Pedido(BaseHTTPRequestHandler):
    def responder(self, codigo, dato):
        cuerpo = json.dumps(dato, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def sesion(self):
        token = self.headers.get("Authorization", "").removeprefix("Bearer ")
        return token, de_quien(token) if token else None

    def do_GET(self):
        if self.path == "/api/estado":
            return self.responder(200, {"agenda": True, "avisos": os.path.exists(ruta("pushover.json"))})
        self.responder(404, {"error": "no existe"})

    def do_POST(self):
        try:
            largo = int(self.headers.get("Content-Length", "0"))
            if not 0 <= largo <= MAX_CUERPO:
                return self.responder(413, {"error": "Demasiado grande."})
            d = json.loads(self.rfile.read(largo) or b"{}")
            if self.path == "/api/entrar":
                ip = self.headers.get("X-Forwarded-For", self.client_address[0]).split(",")[-1].strip()
                usuario, clave = str(d.get("usuario", "")).strip().lower(), str(d.get("clave", ""))
                if not USUARIO.match(usuario) or len(clave) > 200:
                    return self.responder(403, {"error": "Usuario o contraseña incorrectos."})
                return self.responder(*entrar(usuario, clave, ip))
            token, usuario = self.sesion()
            if not usuario:
                return self.responder(401, {"error": "Sesión vencida. Entrá de nuevo."})
            if self.path == "/api/sync":
                return self.responder(200, {"registros": mezclar(usuario, list(d.get("registros", [])))})
            if self.path == "/api/salir":
                with candado:
                    s = leer("sesiones.json", {})
                    s.pop(hashlib.sha256(token.encode()).hexdigest(), None)
                    escribir("sesiones.json", s)
                return self.responder(200, {})
            self.responder(404, {"error": "no existe"})
        except (ValueError, TypeError, AttributeError):
            self.responder(400, {"error": "Pedido inválido."})

    def log_message(self, *a):
        pass


def main():
    os.makedirs(DIR, mode=0o700, exist_ok=True)
    orden = sys.argv[1] if len(sys.argv) > 1 else ""
    if orden == "crear-usuario":
        usuario = input("Usuario (letras minúsculas, sin espacios): ").strip().lower()
        if not USUARIO.match(usuario):
            sys.exit("Usuario inválido.")
        clave = getpass.getpass("Contraseña (10 o más; no se ve al escribir): ")
        if len(clave) < 10 or clave != getpass.getpass("Repetila: "):
            sys.exit("Muy corta o no coinciden. No se guardó nada.")
        crear_usuario(usuario, clave)
        print("Usuario guardado.")
    elif orden == "pushover":
        usuario = input("¿Para qué usuario son los avisos?: ").strip().lower()
        token = getpass.getpass("API Token de Pushover (Enter para saltear): ").strip()
        if not token:
            return print("Sin avisos por ahora.")
        cfg = {"usuario": usuario, "token": token, "user": getpass.getpass("User Key de Pushover: ").strip()}
        mandar_pushover(cfg, "Mi Agenda", "Los avisos quedaron activados.")
        escribir("pushover.json", cfg)
        print("Guardado. Te tiene que haber llegado un aviso de prueba.")
    else:
        threading.Thread(target=hilo_avisos, daemon=True).start()
        ThreadingHTTPServer(("127.0.0.1", PUERTO), Pedido).serve_forever()


if __name__ == "__main__":
    main()

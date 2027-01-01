"""Pruebas de GymTracker en un navegador de verdad, con tamaño de móvil y entrenos inventados.

    python -m pytest tests                        el código de esta carpeta
    GYM_VERSION=973105c python -m pytest tests    otra versión (las que arreglan algo tienen que fallar)
    GYM_CHROME=1 python -m pytest tests           con el Chrome instalado, en un perfil temporal

Nada sale de este PC: el navegador solo resuelve 127.0.0.1, así que ni la copia en el servidor ni el CDN reciben nada.
"""
import json
import os
import subprocess
import threading
import time
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
ESTA = os.environ.get("GYM_VERSION")  # la que se prueba; None es la carpeta tal como está
PUBLICADA = "973105c"  # la que había en el móvil antes de estos arreglos
SITIO = "/Gym-Tracker/"  # la misma ruta que en GitHub Pages
CHART = "https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".json": "application/json", ".png": "image/png", ".svg": "image/svg+xml"}
HOY = date(2027, 1, 15)
ANDROID = "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Mobile Safari/537.36"


def dia(n: int) -> str:
    """La fecha de hace -n días (o dentro de n)."""
    return (HOY + timedelta(days=n)).isoformat()


def archivos(version: str | None) -> dict[str, bytes]:
    if not version:
        return {n: (RAIZ / n).read_bytes() for n in ("index.html", "sw.js", "widget.html", "manifest.json", "icon-192.png", "icon-512.png", "icon.svg")}
    trae = lambda n: subprocess.run(["git", "-C", str(RAIZ), "show", f"{version}:{n}"], capture_output=True, check=True).stdout
    return {n: trae(n) for n in ("index.html", "sw.js", "widget.html", "manifest.json", "icon-192.png", "icon-512.png", "icon.svg")}


class Servidor(ThreadingHTTPServer):
    """Hace de GitHub Pages y del CDN. `modo`: bien, error (503), colgado (acepta y no contesta) o sin (corta). `minutos`: lo que el navegador puede reutilizar sin preguntar."""
    daemon_threads = True

    def __init__(self, sitio: dict[str, bytes]):
        super().__init__(("127.0.0.1", 0), Peticion)
        self.modo, self.pedidos, self.cdn, self.minutos = "bien", [], True, 10  # como GitHub Pages
        self.lento = 0  # segundos que tarda en contestar
        self.casa = f"http://127.0.0.1:{self.server_port}"
        self.publica(sitio)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def publica(self, sitio: dict[str, bytes]):
        # El CDN es otro origen también aquí: el mismo servidor con otro nombre
        cdn = f"http://localhost:{self.server_port}/cdn/chart.js".encode()
        self.sitio = {n: b.replace(CHART.encode(), cdn) for n, b in sitio.items()}

    def handle_error(self, *_):
        pass


class Peticion(BaseHTTPRequestHandler):
    server: Servidor

    def do_GET(self):
        s, ruta = self.server, self.path.split("?")[0]
        s.pedidos.append(ruta)
        if s.modo == "sin":
            return self.connection.close()
        if s.modo == "colgado":
            while s.modo == "colgado":
                time.sleep(0.05)
            return self.connection.close()
        time.sleep(s.lento)
        if s.modo == "error":
            return self.responde(503, b"<h1>503 no disponible</h1>", ".html")
        if ruta == "/cdn/chart.js":
            return self.responde(200, b"window.Chart=class{destroy(){} update(){}};", ".js") if s.cdn else self.connection.close()
        if ruta == "/otra-app/":
            return self.responde(200, b"<title>otra app del mismo dominio</title>", ".html")
        nombre = ruta.removeprefix(SITIO) or "index.html"
        if not ruta.startswith(SITIO) or nombre not in s.sitio:
            return self.responde(404, b"no", ".html")
        self.responde(200, s.sitio[nombre], Path(nombre).suffix)

    def do_PUT(self):  # hace del servidor de la copia
        self.server.pedidos.append("PUT " + self.path)
        self.rfile.read(int(self.headers["Content-Length"]))
        self.responde(200, b"", ".json")

    def responde(self, codigo: int, cuerpo: bytes, tipo: str):
        self.send_response(codigo)
        self.send_header("Content-Type", TIPOS[tipo])
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", f"max-age={self.server.minutos * 60}")
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *_):
        pass


class Movil:
    """La app abierta en el «móvil»: un perfil de navegador vacío, con su almacenamiento."""

    def __init__(self, ctx, servidor: Servidor):
        self.ctx, self.servidor, self.errores = ctx, servidor, []
        self.url = servidor.casa + SITIO

    def pon(self, datos=None, **claves):
        """Lo que hay guardado antes de abrir la app. Un texto se guarda tal cual."""
        p = self.ctx.new_page()
        p.goto(self.url + "icon.svg")
        claves = {"gymtracker_plan_version": "recomp-2027-01", "gymtracker_dow_migrated_v4": "1"} | claves
        if datos is not None:
            claves["gymtracker_data"] = datos
        p.evaluate("c=>Object.entries(c).forEach(([k,v])=>localStorage.setItem(k,typeof v==='string'?v:JSON.stringify(v)))", claves)
        p.close()

    def abre(self, ruta="index.html"):
        p = self.ctx.new_page()
        p.on("pageerror", lambda e: self.errores.append(str(e)))
        p.goto(self.url + ruta, wait_until="load")
        return p

    def fecha(self, dias: int, hora="18:00:00"):
        """Cambia el reloj: `dias` desde HOY."""
        if not self.ctx.pages:
            self.ctx.new_page()
        self.ctx.clock.set_system_time(f"{dia(dias)}T{hora}+01:00")


def guardado(pag, clave="gymtracker_data"):
    return json.loads(pag.evaluate("k=>localStorage.getItem(k)", clave) or "null")


def sesiones(pag, fecha=None, dow=None) -> list[dict]:
    return [s for s in guardado(pag)["sessions"] if fecha in (None, s["date"]) and dow in (None, s["dow"])]


def hechas(sesion: dict) -> int:
    return sum(x["done"] for e in sesion["exercises"] for x in e["sets"])


def serie(sesion: dict, ejercicio: str, n: int) -> dict:
    return next(e for e in sesion["exercises"] if e["name"] == ejercicio)["sets"][n]


PLAN = {
    2: ("Pierna A", [("Sentadilla", "kg", 3), ("Peso muerto rumano", "kg", 3), ("Gemelos", "kg", 2), ("Abdominales", "reps", 3), ("Curl femoral sentado", "kg", 3)]),
    4: ("Push Pecho + Hombros + Tríceps", [("Press inclinado", "kg", 3), ("Press de pecho en máquina", "kg", 3), ("Press militar", "kg", 3), ("Elevaciones laterales", "kg", 4), ("Extensión de tríceps con cuerda", "kg", 3), ("Extensión de tríceps sobre la cabeza", "kg", 2)]),
    5: ("Pull Espalda + Bíceps", [("Dominadas o jalón", "kg+", 3), ("Remo con pecho apoyado", "kg", 3), ("Remo en polea", "kg", 2), ("Pájaros / deltoide posterior", "kg", 3), ("Pullover en polea", "kg", 2), ("Curl con barra", "kg", 3), ("Curl martillo", "kg", 2)]),
}


def sesion(fecha: str, dow: int, hora="19:00", kg=20, reps=10, series=99, maquina=None, **otros) -> dict:
    """Un entreno inventado, con las primeras `series` hechas y el resto en blanco."""
    etiqueta, ejercicios = PLAN[dow]
    lista, n = [], 0
    for i, (nombre, unidad, cuantas) in enumerate(ejercicios):
        sets = []
        for _ in range(cuantas):
            n += 1
            si = n <= series
            sets.append({"value": 0, "done": si, "unit": unidad} if unidad == "reps" else {"kg": kg + i * 5 if si else 0, "reps": reps if si else 0, "done": si, "unit": unidad})
        e = {"name": nombre, "type": "hipertrofia", "unit": unidad, "sets": sets}
        lista.append(e | ({"maquina": maquina} if maquina and nombre in ("Press de pecho en máquina", "Dominadas o jalón") else {}))
    return {"date": fecha, "time": hora, "dow": dow, "label": etiqueta, "exercises": lista} | otros


def historial(*s: dict, pesos=()) -> dict:
    return {"sessions": sorted(s, key=lambda x: (x["date"], x["time"]), reverse=True), "weights": [{"date": d, "kg": k} for d, k in pesos], "maquinasAntiguas": 2}


def meses() -> dict:
    """Un historial de tamaño real: 70 entrenos en unos cinco meses."""
    return historial(*(sesion(dia(-2 * n - 2), (2, 4, 5)[n % 3], kg=20 + n % 7) for n in range(70)), pesos=[(dia(-7), 82.5), (dia(-1), 82)])


@pytest.fixture(scope="session")
def navegador():
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="chrome" if os.environ.get("GYM_CHROME") else None, args=["--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1 , EXCLUDE localhost"])
        yield nav
        nav.close()


@pytest.fixture
def servidor():
    s = Servidor(archivos(ESTA))
    yield s
    s.modo = "sin"
    s.shutdown()


@pytest.fixture
def movil(navegador, servidor):
    ctx = navegador.new_context(viewport={"width": 393, "height": 851}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=ANDROID, locale="es-ES", timezone_id="Europe/Madrid", accept_downloads=True)
    ctx.set_default_timeout(6000)
    ctx.clock.install(time=f"{HOY}T18:00:00+01:00")
    m = Movil(ctx, servidor)
    yield m
    ctx.close()
    assert not m.errores, f"errores de JavaScript: {m.errores}"


# --- Gestos ---

def elige(pag, dow: int):
    """Toca la sesión en la lista de «Hoy»."""
    pag.locator(f"#pageHoy .rot-card[onclick='elegirSesion({dow})']").first.tap()


def marca(pag, dow: int, ej: int, n: int, kg=None, reps=None):
    """Escribe la serie, si se dan los números, y toca su ✓."""
    for q, v in (("kg", kg), ("reps", reps)):
        if v is not None:
            pag.fill(f"#inp_{q}_{dow}_{ej}_{n}", str(v))
    pag.locator(f"#done_{dow}_{ej}_{n}").tap()


def pestana(pag, nombre: str):
    pag.locator(f".nav-btn[onclick=\"goPage('{nombre}')\"]").tap()


def esconde(pag, escondida=True):
    """Como al cambiar de app o bloquear el móvil."""
    pag.evaluate("x=>{Object.defineProperty(document,'hidden',{value:x,configurable:true});Object.defineProperty(document,'visibilityState',{value:x?'hidden':'visible',configurable:true});document.dispatchEvent(new Event('visibilitychange'))}", escondida)


def llena(pag):
    """Deja el almacenamiento del navegador sin sitio."""
    pag.evaluate("""()=>{let t='';for(let n=1<<23;n>=1;n>>=1)try{localStorage.setItem('relleno',t+'x'.repeat(n));t+='x'.repeat(n)}catch(e){}}""")


def vacia_relleno(pag):
    pag.evaluate("()=>Object.keys(localStorage).filter(k=>k.startsWith('relleno')).forEach(k=>localStorage.removeItem(k))")


def aviso(pag) -> str:
    return pag.locator("#toast").inner_text()

"""El service worker: abrir sin red, no quedarse esperando y que una versión nueva llegue al móvil."""
import re
import time

from conftest import ESTA, PUBLICADA, archivos, elige, guardado, hechas, marca, meses, pestana, sesiones, dia


def siguiente() -> dict[str, bytes]:
    """La versión que venga después de la que se prueba: otro número de caché y una marca para reconocerla."""
    a = archivos(ESTA)
    a["sw.js"] = re.sub(rb"gymtracker-v\d+", b"gymtracker-v999", a["sw.js"])
    a["index.html"] = a["index.html"].replace(b"<title>GymTracker</title>", b"<title>La siguiente</title>")
    return a


def cache(sitio: dict[str, bytes]) -> str:
    return re.search(rb"gymtracker-v\d+", sitio["sw.js"])[0].decode()


def instalado(pag, nombre: str):
    """Espera a que el service worker de esa versión esté en marcha."""
    pag.evaluate("""async n=>{for(let i=0;i<100;i++){const r=await navigator.serviceWorker.getRegistration(),k=await caches.keys();
        if(r&&r.active&&r.active.state==='activated'&&!r.installing&&!r.waiting&&k.includes(n)&&k.filter(x=>x.startsWith('gymtracker-')).length===1)return;await new Promise(z=>setTimeout(z,50))}
        throw new Error('no se ha instalado '+n+': '+await caches.keys())}""", nombre)


def abre_y_mide(movil):
    t = time.monotonic()
    p = movil.abre()
    return p, time.monotonic() - t


def test_actualizar_desde_la_publicada_con_historial(movil, servidor):
    """El camino que va a seguir su móvil: la de ahora, con sus entrenos; llega esta; y al rato, sin cobertura."""
    vieja = archivos(PUBLICADA)
    servidor.minutos = 0
    servidor.publica(vieja)
    movil.pon(meses())
    p = movil.abre()
    instalado(p, cache(vieja))
    elige(p, 4)
    marca(p, 4, 0, 0, 60, 8)
    p.wait_for_timeout(900)
    antes = p.evaluate("localStorage.getItem('gymtracker_data')")
    p.close()
    servidor.publica(archivos(ESTA))
    p = movil.abre()
    assert p.evaluate("typeof hayPendiente") == "function", "la versión nueva tiene que salir a la primera"
    assert p.evaluate("localStorage.getItem('gymtracker_data')") == antes
    instalado(p, cache(archivos(ESTA)))
    p.close()
    servidor.modo = "sin"
    p = movil.abre()
    assert p.evaluate("localStorage.getItem('gymtracker_data')") == antes and p.locator("#done_4_0_0").inner_text() == "✓"
    marca(p, 4, 0, 1)
    p.wait_for_timeout(900)
    assert hechas(sesiones(p, dia(0), 4)[0]) == 2 and len(guardado(p)["sessions"]) == 71
    pestana(p, "Progreso")
    assert p.locator("#weightChart").is_visible() and p.evaluate("typeof Chart") == "function"


def test_recien_actualizada_abre_sin_cobertura(movil, servidor):
    servidor.minutos = 0
    p = movil.abre()
    instalado(p, cache(archivos(ESTA)))
    p.close()
    servidor.publica(siguiente())
    p = movil.abre()
    instalado(p, "gymtracker-v999")
    p.close()
    servidor.modo = "sin"
    p = movil.abre()
    assert p.title() == "La siguiente" and p.locator("text=¿Qué toca?").is_visible()


def test_la_version_nueva_llega_en_la_siguiente_apertura(movil, servidor):
    """Aunque el navegador tenga la página de hace un momento y pueda reutilizarla diez minutos."""
    p = movil.abre()
    instalado(p, cache(archivos(ESTA)))
    p.reload()
    p.close()
    servidor.publica(siguiente())
    p = movil.abre()
    assert p.title() == "La siguiente"
    instalado(p, "gymtracker-v999")


def test_red_que_no_contesta(movil, servidor):
    servidor.minutos = 0
    p = movil.abre()
    instalado(p, cache(archivos(ESTA)))
    p.reload()
    p.close()
    servidor.publica(siguiente())
    servidor.modo = "colgado"
    p, segundos = abre_y_mide(movil)
    assert p.locator("text=¿Qué toca?").is_visible() and 2 < segundos < 6
    p.close()
    servidor.modo = "bien"
    p, segundos = abre_y_mide(movil)
    assert p.title() == "La siguiente" and segundos < 2.5, "con red otra vez, la nueva"


def test_la_que_llega_tarde_sale_a_la_siguiente(movil, servidor):
    """Red muy lenta: se abre con la guardada, y la nueva no se pierde."""
    servidor.minutos = 0
    p = movil.abre()
    instalado(p, cache(archivos(ESTA)))
    p.reload()
    p.close()
    nueva = siguiente()
    servidor.publica(archivos(ESTA) | {"index.html": nueva["index.html"]})
    servidor.lento = 4
    p = movil.abre()
    assert p.title() == "GymTracker"
    p.wait_for_timeout(2500)
    servidor.lento = 0
    servidor.modo = "sin"
    p.close()
    p = movil.abre()
    assert p.title() == "La siguiente"


def test_un_error_del_servidor_no_se_guarda(movil, servidor):
    servidor.minutos = 0
    p = movil.abre()
    instalado(p, cache(archivos(ESTA)))
    p.reload()
    p.close()
    for modo in ("error", "sin"):
        servidor.modo = modo
        p = movil.abre()
        assert p.locator("text=¿Qué toca?").is_visible(), modo
        p.close()


def test_no_borra_las_caches_de_las_otras_apps(movil, servidor):
    q = movil.ctx.new_page()
    q.goto(servidor.casa + "/otra-app/")
    q.evaluate("caches.open('eng-app-v41').then(c=>c.put('x',new Response('suyo')))")
    p = movil.abre()
    instalado(p, cache(archivos(ESTA)))
    assert q.evaluate("caches.match('x').then(r=>r&&r.text())") == "suyo"


def test_sin_la_libreria_de_las_graficas(movil, servidor):
    """Si su servidor falla, la app se instala igual; Progreso sale sin gráfica."""
    servidor.cdn = False
    movil.pon(meses())
    p = movil.abre()
    instalado(p, cache(archivos(ESTA)))
    servidor.modo = "sin"
    p.reload()
    pestana(p, "Progreso")
    assert p.locator("#dayChartContainer .prog-fila").count() > 0


def test_el_widget_abre_sin_cobertura(movil, servidor):
    p = movil.abre()
    instalado(p, cache(archivos(ESTA)))
    servidor.modo = "sin"
    w = movil.abre("widget.html")
    assert "SIN TIMER" in w.locator("#status").inner_text()

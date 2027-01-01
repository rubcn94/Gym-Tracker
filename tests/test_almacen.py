"""El historial guardado: dos ventanas, sin espacio y un texto que no se puede leer."""
from conftest import aviso, dia, elige, guardado, hechas, historial, llena, marca, meses, pestana, sesion, sesiones, vacia_relleno


def test_dos_ventanas_no_se_pisan(movil):
    movil.pon(meses())
    a, b = movil.abre(), movil.abre()
    elige(b, 4)
    marca(b, 4, 0, 0, 60, 8)
    b.wait_for_timeout(900)
    pestana(a, "Progreso")  # esta ventana leyó el historial antes que la otra escribiera
    a.fill("#weightInput", "81.5")
    a.locator(".weight-save-btn").tap()
    d = guardado(a)
    assert len(d["sessions"]) == 71 and hechas(sesiones(a, dia(0), 4)[0]) == 1, "el peso de una ventana ha borrado el entreno de la otra"
    assert d["weights"][-1] == {"date": dia(0), "kg": 81.5}


def test_sin_espacio_no_dice_guardada(movil):
    movil.pon(meses())
    p = movil.abre()
    elige(p, 5)
    marca(p, 5, 1, 0, 40, 10)
    p.wait_for_timeout(900)
    llena(p)
    marca(p, 5, 1, 1, 42.5, 9)
    marca(p, 5, 1, 2, 42.5, 8)
    p.locator(".btn-finish").tap()
    assert "✅" not in aviso(p) and "No se ha guardado" in aviso(p)
    p.wait_for_timeout(900)
    assert p.locator("#inp_kg_5_1_2").input_value() == "42.5", "lo apuntado tiene que seguir en pantalla"
    pestana(p, "Config")
    assert p.locator("#pageConfig").is_visible() and p.locator("text=Exportar backup").is_visible(), "sin espacio hay que poder llegar a exportar"
    pestana(p, "Hoy")
    vacia_relleno(p)
    p.locator(".btn-finish").tap()
    assert "✅" in aviso(p)
    assert hechas(sesiones(p, dia(0), 5)[0]) == 3 and len(sesiones(p)) == 71


def test_sin_espacio_el_autoguardado_avisa(movil):
    movil.pon(meses())
    p = movil.abre()
    elige(p, 5)
    llena(p)
    marca(p, 5, 1, 0, 40, 10)
    p.wait_for_timeout(900)
    assert "No se ha guardado" in aviso(p)
    assert len(sesiones(p)) == 70


def test_ilegible_se_aparta_y_avisa(movil):
    roto = '{"sessions":[{"date":"2026-12-29","time":"19:02","dow":4,"label":"Push","exer'
    movil.pon(roto)
    p = movil.abre()
    modal = p.locator("#modalOverlay")
    assert modal.is_visible() and "No puedo leer tu historial" in modal.inner_text()
    textos = lambda q: q.evaluate("Object.values(localStorage)")
    assert roto in textos(p)
    p.locator(".modal-cancel").tap()
    elige(p, 4)
    marca(p, 4, 0, 0, 60, 8)
    p.wait_for_timeout(900)
    assert roto in textos(p) and len(sesiones(p)) == 1, "se sigue pudiendo entrenar, sin perder lo apartado"
    p.reload()
    assert p.locator("#modalOverlay").is_visible(), "avisa hasta que se resuelva"
    with p.expect_download() as d:
        p.locator("#modalConfirmBtn").tap()
    assert d.value.path().read_text(encoding="utf-8") == roto
    p.reload()
    assert not p.locator("#modalOverlay").is_visible() and roto in textos(p), "descargado ya no avisa, pero no se borra"


def test_ilegible_sin_sitio_para_apartarlo(movil):
    roto = '{"sessions":[' + "x" * 300_000
    movil.pon(roto)
    q = movil.ctx.new_page()
    q.goto(movil.url + "icon.svg")
    llena(q)
    p = movil.abre()
    assert "No puedo leer tu historial" in p.locator("#modalOverlay").inner_text()
    p.locator(".modal-cancel").tap()
    vacia_relleno(q)
    elige(p, 4)
    marca(p, 4, 0, 0, 60, 8)
    p.wait_for_timeout(900)
    assert p.evaluate("localStorage.getItem('gymtracker_data')") == roto, "no se escribe encima"


def test_abrir_y_mirar_no_cambia_nada(movil):
    movil.pon(meses())
    p = movil.abre()
    antes = p.evaluate("localStorage.getItem('gymtracker_data')")
    for x in ("Historial", "Progreso", "Config", "Hoy"):
        pestana(p, x)
    for dow in (2, 4, 5):
        elige(p, dow)
        p.locator(".rot-back").tap()
    p.reload()
    assert p.evaluate("localStorage.getItem('gymtracker_data')") == antes


def test_historial_sin_pesos_ni_marca(movil):
    """Como las copias de mayo: sin `weights` ni `maquinasAntiguas`."""
    d = historial(sesion(dia(-3), 2), sesion(dia(-1), 4))
    del d["weights"], d["maquinasAntiguas"]
    movil.pon(d)
    p = movil.abre()
    pestana(p, "Historial")
    assert "2 sesiones registradas" in p.locator("#pageHistorial").inner_text()

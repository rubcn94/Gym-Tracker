"""Corregir y borrar desde el historial: siempre la sesión que se ve, y solo lo que se cambia."""
from conftest import aviso, dia, elige, guardado, hechas, historial, marca, pestana, serie, sesion, sesiones


def abre_dia(pag, n: int):
    pestana(pag, "Historial")
    pag.locator(f".cal-cell[onclick=\"selectCalDay('{dia(n)}')\"]").tap()


def tarjeta(pag, texto: str):
    return pag.locator(".cal-detail-session", has_text=texto)


def test_dos_sesiones_a_la_misma_hora(movil):
    """Hay días de abril con dos sesiones guardadas a la misma hora: se abría siempre la primera."""
    movil.pon(historial(sesion(dia(-2), 2, "22:17"), sesion(dia(-2), 5, "22:17"), sesion(dia(-4), 4)))
    p = movil.abre()
    abre_dia(p, -2)
    tarjeta(p, "Pull").locator(".edit").tap()
    assert "Pull" in p.locator("#editSessionContent").inner_text()
    p.fill("#edit_kg_0_1", "77.5")
    p.locator("text=Guardar cambios").tap()
    assert serie(sesiones(p, dia(-2), 5)[0], "Dominadas o jalón", 1)["kg"] == 77.5
    assert sesiones(p, dia(-2), 2)[0] == sesion(dia(-2), 2, "22:17")
    tarjeta(p, "Pull").locator(".delete").tap()
    assert "Pull" in p.locator("#modalMsg").inner_text()
    p.locator("#modalConfirmBtn").tap()
    assert [s["dow"] for s in sesiones(p)] == [2, 4]


def test_borrar_cuando_otra_ventana_ha_guardado(movil):
    movil.pon(historial(sesion(dia(-2), 2), sesion(dia(-3), 5), sesion(dia(-4), 4)))
    a, b = movil.abre(), movil.abre()
    abre_dia(a, -3)
    tarjeta(a, "Pull").locator(".delete").tap()
    elige(b, 4)
    marca(b, 4, 0, 0, 60, 8)
    b.wait_for_timeout(900)
    a.locator("#modalConfirmBtn").tap()
    assert [(s["date"], s["dow"]) for s in sesiones(a)] == [(dia(0), 4), (dia(-2), 2), (dia(-4), 4)]


def test_guardar_y_editar_abre_la_que_se_toca(movil):
    """Al guardar la sesión en curso cambia el orden de las de hoy y se abría la otra."""
    movil.pon(historial(sesion(dia(0), 5, "18:00"), sesion(dia(-4), 4)))
    p = movil.abre()
    movil.fecha(0, "17:55:00")
    elige(p, 4)
    marca(p, 4, 0, 0, 60, 8)
    p.wait_for_timeout(900)
    abre_dia(p, 0)
    movil.fecha(0, "18:10:00")
    tarjeta(p, "Pull").locator(".edit").tap()
    p.locator("text=Guardar y editar").tap()
    assert "Pull" in p.locator("#editSessionContent").inner_text()


def test_corregir_solo_cambia_lo_tocado(movil):
    """Con la pantalla de corregir abierta, otra ventana apunta una serie más de esa sesión."""
    movil.pon(historial(sesion(dia(-1), 4, series=5)))
    a, b = movil.abre(), movil.abre()
    for p in (a, b):
        abre_dia(p, -1)
        tarjeta(p, "Push").locator(".edit").tap()
    b.fill("#edit_kg_2_0", "35")
    b.fill("#edit_reps_2_0", "9")
    b.locator("#edit_done_2_0").tap()
    b.locator("text=Guardar cambios").tap()
    a.fill("#edit_kg_0_0", "62.5")
    a.locator("text=Guardar cambios").tap()
    s = sesiones(a, dia(-1), 4)[0]
    assert serie(s, "Press inclinado", 0)["kg"] == 62.5 and hechas(s) == 6
    assert serie(s, "Press militar", 0) == {"kg": 35, "reps": 9, "done": True, "unit": "kg"}


def test_corregir_la_maquina_y_no_la_de_al_lado(movil):
    movil.pon(historial(sesion(dia(-1), 4, maquina="Negra"), sesion(dia(-3), 4, maquina="Negra")))
    p = movil.abre()
    abre_dia(p, -1)
    tarjeta(p, "Push").locator(".edit").tap()
    p.locator("#maq_edit_1 [data-m=Amarilla]").tap()
    p.locator("text=Guardar cambios").tap()
    assert [s["exercises"][1]["maquina"] for s in sesiones(p)] == ["Amarilla", "Negra"]
    assert "actualizada" in aviso(p)


def test_sesion_borrada_en_otra_ventana(movil):
    movil.pon(historial(sesion(dia(-1), 4), sesion(dia(-3), 2)))
    a, b = movil.abre(), movil.abre()
    for p in (a, b):
        abre_dia(p, -1)
    tarjeta(b, "Push").locator(".delete").tap()
    b.locator("#modalConfirmBtn").tap()
    tarjeta(a, "Push").locator(".edit").tap()
    assert "ha cambiado" in aviso(a) and not a.locator("#pageEditSession").is_visible()
    assert [s["dow"] for s in guardado(a)["sessions"]] == [2]

"""Tocar ✓ sin escribir nada: pone lo de la última vez y arranca el descanso."""
from conftest import aviso, dia, elige, guardado, hechas, historial, marca, serie, sesion, sesiones


def valores(pag, dow, ej, n):
    return tuple(pag.locator(f"#inp_{q}_{dow}_{ej}_{n}").input_value() for q in ("kg", "reps"))


def descanso(pag):
    """(ejercicio, segundos) del descanso en marcha, o None."""
    st = guardado(pag, "restTimerState")
    return (st["exName"], st["secs"]) if st and st["running"] else None


def test_rellena_y_arranca_el_descanso(movil):
    movil.pon(historial(sesion(dia(-3), 2, kg=80, reps=9), sesion(dia(-9), 2, kg=70)))
    p = movil.abre()
    elige(p, 2)
    marca(p, 2, 0, 0)
    assert valores(p, 2, 0, 0) == ("80", "9") and descanso(p) == ("Sentadilla", 150)
    assert p.locator("#floatingTimer").is_visible() and "Parar" in p.locator("#timerBtn_2_0").inner_text()
    marca(p, 2, 0, 1, kg=85)
    assert valores(p, 2, 0, 1) == ("85", "9"), "lo escrito se respeta; lo vacío, lo de la última vez"
    p.wait_for_timeout(900)
    s = sesiones(p, dia(0))[0]
    assert serie(s, "Sentadilla", 0) == {"kg": 80, "reps": 9, "done": True, "unit": "kg"} and hechas(s) == 2
    assert serie(s, "Sentadilla", 2) == {"kg": 0, "reps": 0, "done": False, "unit": "kg"}, "las que no se tocan siguen en blanco"


def test_sin_valor_anterior_no_inventa(movil):
    movil.pon(historial(sesion(dia(-3), 4)))
    p = movil.abre()
    elige(p, 2)
    marca(p, 2, 0, 0)
    assert valores(p, 2, 0, 0) == ("", "") and descanso(p) == ("Sentadilla", 150)
    p.wait_for_timeout(900)
    assert serie(sesiones(p, dia(0))[0], "Sentadilla", 0) == {"kg": 0, "reps": 0, "done": True, "unit": "kg"}


def test_desmarcar_quita_solo_lo_que_puso_la_app(movil):
    movil.pon(historial(sesion(dia(-3), 2, kg=80, reps=9)))
    p = movil.abre()
    elige(p, 2)
    marca(p, 2, 0, 0)
    marca(p, 2, 0, 0)
    assert valores(p, 2, 0, 0) == ("", "") and descanso(p) is None
    assert not p.locator("#floatingTimer").is_visible() and "2:30 min" in p.locator("#restbox_2_0").inner_text() and "Iniciar" in p.locator("#timerBtn_2_0").inner_text()
    marca(p, 2, 0, 1, kg=85)
    p.reload()  # tiene que acordarse también al reabrir
    marca(p, 2, 0, 1)
    assert valores(p, 2, 0, 1) == ("85", "")
    marca(p, 2, 0, 2)
    p.fill("#inp_reps_2_0_2", "7")
    marca(p, 2, 0, 2)
    assert valores(p, 2, 0, 2) == ("", "7"), "lo que cambió él se queda"
    p.wait_for_timeout(900)
    s = sesiones(p, dia(0))[0]
    assert hechas(s) == 0 and [x["kg"] for x in s["exercises"][0]["sets"]] == [0, 85, 0]


def test_desmarcar_otra_serie_no_para_el_descanso(movil):
    movil.pon(historial(sesion(dia(-3), 2)))
    p = movil.abre()
    elige(p, 2)
    marca(p, 2, 0, 0)
    marca(p, 2, 0, 1)
    marca(p, 2, 0, 0)
    assert descanso(p) == ("Sentadilla", 150)


def test_descanso_que_ya_habia_arrancado_el(movil):
    movil.pon(historial(sesion(dia(-3), 2)))
    p = movil.abre()
    elige(p, 2)
    p.locator("#timerBtn_2_1").tap()
    fin = guardado(p, "restTimerState")["endTime"]
    p.wait_for_timeout(1200)
    marca(p, 2, 1, 0)
    assert guardado(p, "restTimerState")["endTime"] == fin, "no vuelve a empezar"
    marca(p, 2, 1, 1)
    assert guardado(p, "restTimerState")["endTime"] > fin, "el de la serie siguiente sí"
    p.locator("#timerBtn_2_1").tap()
    assert descanso(p) is None


def test_superserie(movil):
    movil.pon(historial(sesion(dia(-3), 2)))
    p = movil.abre()
    elige(p, 2)
    marca(p, 2, 2, 0)  # gemelos
    assert valores(p, 2, 2, 0) == ("30", "10") and descanso(p) is None
    p.wait_for_timeout(900)
    caja, cabecera = p.locator("#exblock_3").bounding_box(), p.locator(".header").bounding_box()
    assert cabecera["y"] + cabecera["height"] <= caja["y"] < 300, "los abdominales quedan a la vista, debajo de la cabecera"
    marca(p, 2, 3, 0)
    assert descanso(p) == ("Abdominales", 60)
    marca(p, 2, 4, 0)
    assert descanso(p) == ("Curl femoral sentado", 60)


def test_el_boton_no_se_mueve_al_arrancar_el_descanso(movil):
    movil.pon(historial(sesion(dia(-3), 2)))
    p = movil.abre()
    elige(p, 2)
    boton = p.locator("#done_2_1_0")
    boton.scroll_into_view_if_needed()
    p.evaluate("scrollBy(0,200)")
    antes = boton.bounding_box()["y"]
    boton.tap()
    p.wait_for_timeout(300)
    assert abs(boton.bounding_box()["y"] - antes) < 2


def test_recargar_a_mitad_no_cuenta_hoy_como_la_ultima_vez(movil):
    movil.pon(historial(sesion(dia(-3), 2, kg=80, reps=9)))
    p = movil.abre()
    elige(p, 2)
    marca(p, 2, 0, 0, 100, 3)
    p.wait_for_timeout(900)
    p.reload()
    assert p.locator("#inp_kg_2_0_1").get_attribute("placeholder") == "80"
    marca(p, 2, 0, 1)
    assert valores(p, 2, 0, 1) == ("80", "9") and valores(p, 2, 0, 0) == ("100", "3")


def test_la_ultima_vez_es_la_ultima_con_numeros(movil):
    """Antes, un ✓ sin escribir guardaba 0 kg × 0: esa sesión no dice nada."""
    vacia = sesion(dia(-3), 2)
    for x in vacia["exercises"][0]["sets"]:
        x.update(kg=0, reps=0)
    movil.pon(historial(vacia, sesion(dia(-9), 2, kg=70, reps=9)))
    p = movil.abre()
    elige(p, 2)
    marca(p, 2, 0, 0)
    assert valores(p, 2, 0, 0) == ("70", "9")


def test_dos_maquinas_no_se_mezclan(movil):
    movil.pon(historial(sesion(dia(-3), 4, kg=75, maquina="Amarilla"), sesion(dia(-9), 4, kg=45, maquina="Negra"), sesion(dia(-1), 4, kg=60)))
    p = movil.abre()
    elige(p, 4)
    marca(p, 4, 1, 0)
    assert valores(p, 4, 1, 0) == ("", "") and "Elige la máquina" in aviso(p)
    marca(p, 4, 1, 2, 52.5, 11)
    p.locator("#maq_4_1 [data-m=Negra]").tap()
    assert valores(p, 4, 1, 0) == ("50", "10"), "al elegirla pone los suyos"
    marca(p, 4, 1, 1)
    assert valores(p, 4, 1, 1) == ("50", "10")
    p.locator("#maq_4_1 [data-m=Amarilla]").tap()
    assert valores(p, 4, 1, 0) == valores(p, 4, 1, 1) == ("80", "10"), "era la otra: cambia lo que puso la app"
    assert valores(p, 4, 1, 2) == ("52.5", "11"), "lo que escribió él, no"
    p.wait_for_timeout(2300)
    ex = sesiones(p, dia(0))[0]["exercises"][1]
    assert ex["maquina"] == "Amarilla" and [x["kg"] for x in ex["sets"]] == [80, 80, 52.5] and all(x["done"] for x in ex["sets"])


def test_maquina_sin_entrenos_no_hereda_de_la_otra(movil):
    movil.pon(historial(sesion(dia(-3), 4, kg=75, maquina="Amarilla")))
    p = movil.abre()
    elige(p, 4)
    p.locator("#maq_4_1 [data-m=Negra]").tap()
    marca(p, 4, 1, 0)
    assert valores(p, 4, 1, 0) == ("", "")


def test_guardar_para_el_ultimo_descanso(movil):
    movil.pon(historial(sesion(dia(-3), 2)))
    p = movil.abre()
    elige(p, 2)
    marca(p, 2, 4, 2)
    p.locator(".btn-finish").tap()
    assert descanso(p) is None and not p.locator("#floatingTimer").is_visible()

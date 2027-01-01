"""La sesión a medias: un entreno normal, retomarlo, corregir por el medio, cerrar de golpe y cambiar de día."""
import hashlib

import pytest

from conftest import ESTA, PUBLICADA, archivos, aviso, dia, elige, esconde, guardado, hechas, historial, llena, marca, meses, pestana, serie, sesion, sesiones, vacia_relleno


def entrena(pag, dow: int, hasta=99):
    """Toca el ✓ de las primeras series, con sus números escritos."""
    botones = pag.locator("#pageHoy .set-done-btn").evaluate_all("b=>b.map(x=>x.id.split('_').slice(2).map(Number))")
    for ej, n in botones[:hasta]:
        con_kg = pag.locator(f"#inp_kg_{dow}_{ej}_{n}").count()
        marca(pag, dow, ej, n, *((30 + ej * 5, 12 - n) if con_kg else ()))
    return len(botones[:hasta])


def test_entreno_completo(movil):
    movil.pon(meses())
    p = movil.abre()
    antes = guardado(p)
    elige(p, 4)
    p.locator("#maq_4_1 [data-m=Negra]").tap()
    assert entrena(p, 4) == 18
    p.locator(".btn-finish").tap()
    assert "✅" in aviso(p)
    p.locator("text=¿Qué toca?").wait_for()
    s = sesiones(p, dia(0))
    assert len(s) == 1 and hechas(s[0]) == 18 and s[0]["label"] == "Push Pecho + Hombros + Tríceps"
    assert serie(s[0], "Press militar", 1) == {"kg": 40, "reps": 11, "done": True, "unit": "kg"}
    assert s[0]["exercises"][1]["maquina"] == "Negra"
    assert guardado(p)["sessions"][1:] == antes["sessions"] and guardado(p)["weights"] == antes["weights"], "los demás entrenos no se tocan"
    assert p.evaluate("localStorage.getItem('gymtracker_temp')") is None
    elige(p, 4)
    assert "Sesión completada" in p.locator("#pageHoy").inner_text()


def test_mismos_campos_que_la_version_anterior(movil, navegador, servidor):
    """El mismo entreno en la versión publicada y en esta deja lo mismo guardado."""
    def hace(m):
        m.pon(meses())
        p = m.abre()
        for dow in (4, 2, 1):
            elige(p, dow)
            if dow == 4:
                p.locator("#maq_4_1 [data-m=Amarilla]").tap()
            if dow == 1:
                p.fill("#inp_speed_1_0", "9")
                p.fill("#inp_km_1_1", "1.8")
                p.fill("#inp_1_0_0", "2")
                p.locator("#done_1_0_0").tap()
                p.locator("#done_1_1_0").tap()
            else:
                entrena(p, dow, 9)
            p.locator(".btn-finish").tap()
            p.locator("text=¿Qué toca?").wait_for()
        return guardado(p)
    nueva = hace(movil)
    servidor.publica(archivos(PUBLICADA))
    ctx = navegador.new_context(viewport={"width": 393, "height": 851}, is_mobile=True, has_touch=True, timezone_id="Europe/Madrid", locale="es-ES", service_workers="block")
    ctx.clock.install(time=f"{dia(0)}T18:00:00+01:00")
    vieja = hace(type(movil)(ctx, servidor))
    ctx.close()
    assert nueva == vieja


def test_retomar_a_medias_el_mismo_dia(movil):
    movil.pon(meses())
    p = movil.abre()
    elige(p, 5)
    entrena(p, 5, 7)
    p.close()
    p = movil.abre()
    assert p.locator("#inp_kg_5_1_2").input_value() == "35" and p.locator("#done_5_2_0").inner_text() == "✓", "se abre por donde iba"
    entrena_desde = [(2, 1), (3, 0), (3, 1)]
    for ej, n in entrena_desde:
        marca(p, 5, ej, n, 22.5, 15)
    p.wait_for_timeout(900)
    s = sesiones(p, dia(0))
    assert len(s) == 1 and hechas(s[0]) == 10 and serie(s[0], "Dominadas o jalón", 0)["kg"] == 30


def test_tocar_justo_despues_de_guardar(movil):
    """Guardar Sesión y, antes de que cambie la pantalla, otro ✓: la sesión se quedaba en una serie."""
    movil.pon(meses())
    p = movil.abre()
    elige(p, 4)
    entrena(p, 4, 14)
    p.locator(".btn-finish").tap()
    p.evaluate("toggleDone(4,4,1)")  # dentro de los 600 ms
    p.locator("text=¿Qué toca?").wait_for()
    p.wait_for_timeout(700)
    assert hechas(sesiones(p, dia(0), 4)[0]) == 15
    elige(p, 4)
    marca(p, 4, 4, 2, 50, 10)
    p.wait_for_timeout(900)
    s = sesiones(p, dia(0), 4)
    assert len(s) == 1 and hechas(s[0]) == 16 and serie(s[0], "Press inclinado", 2)["kg"] == 30
    assert p.locator("#pageHoy .set-done-btn.done").count() == 16


def test_corregir_a_mitad_no_vuelve_el_valor_viejo(movil):
    movil.pon(meses())
    p = movil.abre()
    elige(p, 4)
    marca(p, 4, 0, 0, 600, 8)  # un cero de más
    marca(p, 4, 0, 1, 60, 8)
    p.wait_for_timeout(900)
    pestana(p, "Historial")
    p.locator(f".cal-cell[onclick=\"selectCalDay('{dia(0)}')\"]").tap()
    p.locator(".cal-detail-session .edit").first.tap()
    p.locator("text=Guardar y editar").tap()
    p.fill("#edit_kg_0_0", "62.5")
    p.locator("text=Guardar cambios").tap()
    pestana(p, "Hoy")
    assert p.locator("#inp_kg_4_0_0").input_value() == "62.5"
    marca(p, 4, 0, 2, 60, 7)
    p.wait_for_timeout(900)
    s = sesiones(p, dia(0), 4)[0]
    assert serie(s, "Press inclinado", 0)["kg"] == 62.5 and hechas(s) == 3


def test_la_misma_sesion_en_dos_ventanas(movil):
    movil.pon(meses())
    a, b = movil.abre(), movil.abre()
    elige(a, 4)
    elige(b, 4)
    for n in range(3):
        marca(a, 4, 0, n, 60, 8)
    a.wait_for_timeout(900)
    marca(b, 4, 1, 0, 50, 10)
    b.wait_for_timeout(900)
    marca(a, 4, 2, 0, 30, 9)
    a.wait_for_timeout(900)
    s = sesiones(a, dia(0), 4)
    assert len(s) == 1 and hechas(s[0]) == 5
    for p in (a, b):
        assert p.locator("#pageHoy .set-done-btn.done").count() == 5, "las dos enseñan lo mismo"


@pytest.mark.parametrize("como", ["cerrar", "esconder"])
def test_cerrar_justo_tras_la_ultima_serie(movil, como):
    movil.pon(meses())
    p = movil.abre()
    elige(p, 4)
    entrena(p, 4, 5)
    p.wait_for_timeout(900)
    marca(p, 4, 1, 2, 47.5, 10)
    if como == "esconder":
        esconde(p)
    else:
        movil.ctx.new_page()
        with p.expect_event("close"):
            p.close(run_before_unload=True)
    movil.fecha(1)
    q = movil.abre()
    assert len(sesiones(q, dia(1))) == 0
    s = sesiones(q, dia(0), 4)
    assert len(s) == 1 and hechas(s[0]) == 6 and serie(s[0], "Press de pecho en máquina", 2)["kg"] == 47.5
    assert q.locator("text=¿Qué toca?").is_visible()


def test_apagon_justo_tras_la_ultima_serie(movil):
    """El navegador muere sin avisar: lo del borrador pasa al historial al abrir otro día, con su fecha."""
    movil.pon(meses())
    p = movil.abre()
    elige(p, 4)
    entrena(p, 4, 5)
    p.wait_for_timeout(900)
    temp = p.evaluate("[toggleDone(4,1,2),localStorage.getItem('gymtracker_temp')][1]")
    datos = p.evaluate("localStorage.getItem('gymtracker_data')")
    p.close()
    movil.pon(datos, gymtracker_temp=temp)
    movil.fecha(3)
    q = movil.abre()
    s = sesiones(q, dia(0), 4)
    assert len(s) == 1 and hechas(s[0]) == 6 and not sesiones(q, dia(3)) and s[0]["time"] == "18:00"


def test_primera_serie_y_apagon(movil):
    """Ni siquiera dio tiempo a crear la sesión en el historial."""
    movil.pon(meses())
    p = movil.abre()
    elige(p, 5)
    p.fill("#inp_kg_5_0_0", "70")
    p.fill("#inp_reps_5_0_0", "9")
    temp = p.evaluate("[toggleDone(5,0,0),localStorage.getItem('gymtracker_temp')][1]")
    p.close()
    movil.pon(meses(), gymtracker_temp=temp)
    movil.fecha(1)
    q = movil.abre()
    s = sesiones(q, dia(0))
    assert len(s) == 1 and hechas(s[0]) == 1 and len(s[0]["exercises"]) == 7
    assert serie(s[0], "Dominadas o jalón", 0) == {"kg": 70, "reps": 9, "done": True, "unit": "kg+"}


def test_la_copia_del_servidor_lleva_la_ultima_serie(movil, servidor):
    """Al esconder la app se guarda y se sube a la vez: primero, guardar."""
    movil.pon(meses(), gymtracker_nube={"clave": "ab" * 32, "url": servidor.casa + "/nube"})
    p = movil.abre()
    elige(p, 4)
    marca(p, 4, 0, 0, 60, 8)
    esconde(p)
    p.wait_for_function("localStorage.getItem('gymtracker_nube_hecho')")
    datos = p.evaluate("localStorage.getItem('gymtracker_data')")
    assert len(sesiones(p)) == 71 and guardado(p, "gymtracker_nube_hecho")["huella"] == hashlib.sha256(datos.encode()).hexdigest()
    assert servidor.pedidos.count("PUT /nube/copia-gym") == 1


def test_cardio_con_km_y_pulso(movil):
    movil.pon(meses())
    p = movil.abre()
    elige(p, 1)
    p.fill("#inp_km_1_1", "2.4")
    p.evaluate("Object.assign(HR._state,{connected:true,bpm:140})")
    p.evaluate("HR.toggleRec(1,0)")
    p.evaluate("for(let i=0;i<60;i++)HR._state.samples.push([Date.now()+i*1000,150])")
    p.evaluate("HR.toggleRec(1,0)")
    p.locator("#done_1_0_0").tap()
    p.wait_for_timeout(900)
    a, b = sesiones(p, dia(0), 1)[0]["exercises"]
    assert (a["speed"], a["incline"], a["hr"]["avg"], a["hr"]["secs"]) == (8, 1, 150, 59) and a["sets"][0]["done"]
    assert b["km"] == 2.4


def test_app_abierta_toda_la_noche(movil):
    movil.pon(meses())
    p = movil.abre()
    elige(p, 4)
    entrena(p, 4, 6)
    esconde(p)
    movil.fecha(1, "17:00:00")
    esconde(p, False)
    assert p.locator("text=¿Qué toca?").is_visible()
    elige(p, 4)
    assert p.locator("#pageHoy .set-done-btn.done").count() == 0
    marca(p, 4, 0, 0, 65, 8)
    p.wait_for_timeout(900)
    assert hechas(sesiones(p, dia(0), 4)[0]) == 6 and hechas(sesiones(p, dia(1), 4)[0]) == 1


def test_otra_sesion_el_mismo_dia(movil):
    movil.pon(meses())
    p = movil.abre()
    elige(p, 4)
    entrena(p, 4, 4)
    p.locator(".rot-back").tap()
    elige(p, 2)
    entrena(p, 2, 3)
    p.wait_for_timeout(900)
    assert [hechas(sesiones(p, dia(0), d)[0]) for d in (4, 2)] == [4, 3]


def test_sin_espacio_al_cambiar_de_sesion_no_se_pierde(movil):
    movil.pon(meses())
    p = movil.abre()
    elige(p, 4)
    llena(p)
    marca(p, 4, 0, 0, 60, 8)
    p.locator(".rot-back").tap()
    elige(p, 2)
    marca(p, 2, 0, 0, 80, 6)
    vacia_relleno(p)
    marca(p, 2, 0, 1, 80, 6)
    p.wait_for_timeout(900)
    assert [hechas(sesiones(p, dia(0), d)[0]) for d in (4, 2)] == [1, 2]


def test_exportar_sin_espacio_lleva_lo_pendiente(movil):
    import json
    movil.pon(meses())
    p = movil.abre()
    elige(p, 4)
    llena(p)
    marca(p, 4, 0, 0, 60, 8)
    pestana(p, "Config")
    with p.expect_download() as d:
        p.locator("text=Exportar backup").tap()
    s = json.loads(d.value.path().read_text(encoding="utf-8"))["sessions"]
    assert len(s) == 71 and hechas(s[0]) == 1


def test_borrar_la_sesion_a_medias(movil):
    movil.pon(meses())
    p = movil.abre()
    elige(p, 4)
    entrena(p, 4, 4)
    pestana(p, "Historial")
    p.locator(f".cal-cell[onclick=\"selectCalDay('{dia(0)}')\"]").tap()
    p.locator(".cal-detail-session .delete").first.tap()
    p.locator("#modalConfirmBtn").tap()
    pestana(p, "Hoy")
    assert p.locator("#pageHoy .set-done-btn.done").count() == 0
    assert not sesiones(p, dia(0))


def test_actualizar_con_la_sesion_a_medias(movil, servidor):
    """Empieza el entreno con la versión publicada, llega esta y sigue."""
    servidor.minutos = 0  # entre una versión y otra pasan más de diez
    servidor.publica(archivos(PUBLICADA))
    movil.pon(meses())
    p = movil.abre()
    elige(p, 4)
    entrena(p, 4, 7)
    p.wait_for_timeout(900)
    p.evaluate("[document.getElementById('inp_kg_4_2_1').value='45',document.getElementById('inp_reps_4_2_1').value='9',toggleDone(4,2,1)]")
    datos, temp = p.evaluate("[localStorage.getItem('gymtracker_data'),localStorage.getItem('gymtracker_temp')]")
    p.close()
    movil.pon(datos, gymtracker_temp=temp)  # cerrada antes del autoguardado
    servidor.publica(archivos(ESTA))
    q = movil.abre()
    assert q.evaluate("typeof hayPendiente") == "function"
    s = sesiones(q, dia(0), 4)
    assert len(s) == 1 and hechas(s[0]) == 8 and serie(s[0], "Press militar", 1)["kg"] == 45
    assert q.locator("#pageHoy .set-done-btn.done").count() == 8
    marca(q, 4, 2, 2, 45, 8)
    q.wait_for_timeout(900)
    assert hechas(sesiones(q, dia(0), 4)[0]) == 9 and len(sesiones(q)) == 71


def test_la_version_anterior_sigue_con_lo_de_esta(movil, servidor):
    """Si hubiera que volver atrás a mitad de un entreno."""
    servidor.minutos = 0
    movil.pon(meses())
    p = movil.abre()
    elige(p, 4)
    p.locator("#maq_4_1 [data-m=Negra]").tap()
    entrena(p, 4, 7)
    p.wait_for_timeout(900)
    datos, temp = p.evaluate("[localStorage.getItem('gymtracker_data'),localStorage.getItem('gymtracker_temp')]")
    p.close()
    movil.pon(datos, gymtracker_temp=temp)
    servidor.publica(archivos(PUBLICADA))
    q = movil.abre()
    assert q.evaluate("typeof hayPendiente") == "undefined"
    assert q.locator("#pageHoy .set-done-btn.done").count() == 7
    marca(q, 4, 2, 1, 45, 9)
    q.wait_for_timeout(900)
    s = sesiones(q, dia(0), 4)
    assert len(s) == 1 and hechas(s[0]) == 8 and s[0]["exercises"][1]["maquina"] == "Negra"
    for x in ("Historial", "Progreso", "Config", "Hoy"):
        pestana(q, x)

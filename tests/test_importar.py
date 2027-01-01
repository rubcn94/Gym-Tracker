"""Importar copias: las de antes de mayo de 2026 llevan otras claves, y las hay con más series que lo guardado."""
import copy
import json

from conftest import aviso, dia, guardado, hechas, historial, meses, pestana, serie, sesion, sesiones

# Las claves de antes, las de ahora y los ejercicios, inventados
ANTIGUAS = {"Espalda + Bíceps": (1, 2), "Pecho + Tríceps": (2, 4), "Hombros + Core": (3, 5), "Piernas": (4, 6), "Full Body Fuerza": (5, 0)}


def antigua(fecha: str, nombre: str, vieja: bool) -> dict:
    s = sesion(fecha, 2)
    return s | {"label": nombre, "dow": ANTIGUAS[nombre][0 if vieja else 1]}


def abril(vieja: bool) -> list[dict]:
    return [antigua(f"2026-04-{20 + i}", nombre, vieja) for i, nombre in enumerate(ANTIGUAS)]


def gemelas(vieja: bool) -> list[dict]:
    """Algún día de abril quedó guardado dos veces, con dos claves; al convertir el historial, las dos pasaron a la misma."""
    return [antigua("2026-04-23", "Hombros + Core", vieja) | ({"dow": d} if vieja else {}) for d in (3, 4)]


def importa(pag, datos):
    pestana(pag, "Config")
    pag.set_input_files("#importFile", {"name": "copia.json", "mimeType": "application/json", "buffer": (datos if isinstance(datos, str) else json.dumps(datos)).encode()})
    pag.locator("#ultimoArchivo").wait_for()


def test_copia_antigua_no_duplica(movil):
    mias = historial(*abril(False), *gemelas(False), *meses()["sessions"])
    movil.pon(mias)
    p = movil.abre()
    importa(p, {"sessions": abril(True) + gemelas(True)})
    assert len(sesiones(p)) == 77 and "Ya los tenías todos" in p.locator("#ultimoArchivo").inner_text()
    assert guardado(p) == mias


def test_copia_antigua_en_un_movil_nuevo(movil):
    p = movil.abre()
    importa(p, {"sessions": abril(True)})
    assert {s["label"]: s["dow"] for s in sesiones(p)} == {n: k[1] for n, k in ANTIGUAS.items()}
    importa(p, {"sessions": abril(True)})
    assert len(sesiones(p)) == 5
    p.reload()
    assert len(sesiones(p)) == 5


def test_restaurar_entera_en_un_movil_nuevo(movil):
    copia = meses()
    p = movil.abre()
    importa(p, copia)
    assert guardado(p) == copia, "sale lo mismo que entró"


def test_completa_una_sesion_danada(movil):
    buena = sesion(dia(-3), 4, maquina="Negra")
    mala = copy.deepcopy(buena)
    for e in mala["exercises"]:
        e.pop("maquina", None)
        for x in e["sets"]:
            x.update(kg=0, reps=0, done=False)
    mala["exercises"][0]["sets"][0].update(kg=62.5, reps=8, done=True)  # corregida a mano: la copia dice otra cosa
    movil.pon(historial(mala, sesion(dia(-5), 2)))
    p = movil.abre()
    importa(p, historial(buena, sesion(dia(-5), 2)))
    texto = p.locator("#modalMsg").inner_text()
    assert "aquí tiene 1 serie y en la copia, 18" in texto and "17" in texto
    assert guardado(p)["sessions"][0] == mala, "sin decir que sí no se cambia"
    p.locator("#modalConfirmBtn").tap()
    assert "17 series recuperadas" in aviso(p) and not p.locator("#modalOverlay").is_visible()
    s = sesiones(p, dia(-3))[0]
    assert hechas(s) == 18 and len(sesiones(p)) == 2
    assert serie(s, "Press inclinado", 0) == {"kg": 62.5, "reps": 8, "done": True, "unit": "kg"}
    assert serie(s, "Press inclinado", 1) == serie(buena, "Press inclinado", 1)
    assert s["exercises"][1]["maquina"] == "Negra"


def test_pregunta_una_a_una_y_se_puede_decir_que_no(movil):
    movil.pon(historial(sesion(dia(-3), 4, series=2), sesion(dia(-5), 2, series=3)))
    p = movil.abre()
    importa(p, historial(sesion(dia(-3), 4), sesion(dia(-5), 2)))
    assert "Push" in p.locator("#modalMsg").inner_text()
    p.locator(".modal-cancel").tap()
    assert "Pierna A" in p.locator("#modalMsg").inner_text()
    p.locator("#modalConfirmBtn").tap()
    assert [hechas(s) for s in sesiones(p)] == [2, 14]


def test_no_toca_lo_corregido_ni_pregunta_de_mas(movil):
    """La copia es de antes de corregir: mismas series, otros números. Y otra con menos series que aquí."""
    mias = historial(sesion(dia(-3), 4, kg=40), sesion(dia(-5), 2))
    movil.pon(mias)
    p = movil.abre()
    importa(p, historial(sesion(dia(-3), 4, kg=35), sesion(dia(-5), 2, series=4)))
    assert not p.locator("#modalOverlay").is_visible() and guardado(p) == mias


def test_no_mezcla_maquinas(movil):
    mia = sesion(dia(-3), 4, series=4, maquina="Amarilla")
    movil.pon(historial(mia))
    p = movil.abre()
    importa(p, historial(sesion(dia(-3), 4, maquina="Negra")))
    p.locator("#modalConfirmBtn").tap()
    ex = sesiones(p)[0]["exercises"][1]
    assert ex == mia["exercises"][1], "el press de pecho se queda con su única serie, en la Amarilla"
    assert hechas(sesiones(p)[0]) == 16


def test_archivo_que_no_vale(movil):
    movil.pon(meses())
    p = movil.abre()
    antes = p.evaluate("localStorage.getItem('gymtracker_data')")
    for malo in ("{roto", "[]", "null", '{"sessions":[null]}', '{"sessions":[{"date":"2026-01-01","exercises":[{"name":"x"}]}]}'):
        importa(p, malo)
        assert "no es una copia" in p.locator("#ultimoArchivo").inner_text()
        assert p.evaluate("localStorage.getItem('gymtracker_data')") == antes


def test_importar_tras_un_historial_ilegible(movil):
    movil.pon('{"sessions":[{')
    p = movil.abre()
    p.locator(".modal-cancel").tap()
    importa(p, meses())
    assert len(sesiones(p)) == 70
    p.reload()
    assert not p.locator("#modalOverlay").is_visible()
    assert '{"sessions":[{' in p.evaluate("Object.values(localStorage)")

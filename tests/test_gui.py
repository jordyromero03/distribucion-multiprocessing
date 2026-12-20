"""Bloque 3: formulario, ejecución, cancelación, errores y cierre de la ventana real (se omite sin pantalla)."""
import gc
import multiprocessing
import sys
import time
from pathlib import Path

import pytest

from distribucion.configuracion import ErrorConfiguracion, cargar_caso
from distribucion.gui.formulario import (
    MULTIPROCESO, SECUENCIAL, Corrida, comparar, leer_parametros)
from distribucion.limites import MAX_LOTES
from distribucion.resultados import Acumulador
from distribucion.secuencial import ejecutar_secuencial

tk = pytest.importorskip("tkinter")
from distribucion.gui import app as modulo_app  # noqa: E402

import trabajadores_falsos  # noqa: E402

CASO = str(Path(__file__).resolve().parents[1] / "datos" / "caso_distribucion.json")
PLAZO_S = 60


@pytest.fixture
def textos():
    return {"dias": "1000", "semilla_base": "2026", "trabajadores": "2", "tamano_lote": "100",
            "probabilidad_incidente": "0,10", "demora_incidente_minutos": "20"}


@pytest.fixture
def crear():
    apps = []

    def _crear(ruta=CASO, **valores):
        try:
            app = modulo_app.AplicacionDistribucion(ruta)
        except tk.TclError as error:
            pytest.skip(f"sin pantalla: {error}")
        apps.append(app)
        for clave, valor in valores.items():
            app.textos[clave].set(str(valor))
        return app

    yield _crear
    for app in apps:
        try:
            app.cerrar()
        except tk.TclError:
            pass  # la propia prueba ya cerró la ventana
    apps.clear()
    # las variables de Tk de las ventanas cerradas se liberan aquí, en el hilo principal; si las libera el
    # recolector desde el hilo interno de una Queue, ese hilo espera a Tk y los lotes no salen
    gc.collect()
    assert multiprocessing.active_children() == []


def diagnostico(app):
    c = app._coordinador
    if c is None:
        return f"secuencial={app._secuencial is not None}, pendiente={app._pendiente}"
    return (f"pendiente={app._pendiente}, coordinador={c.estado}, lotes {c._lotes_recibidos}/{c._lotes_totales} "
            f"enviados {c._lotes_enviados}, centinelas {c._centinelas_enviados}, FIN de {sorted(c._finalizados)}, "
            f"pids {c.pids}, codigos {[p.exitcode for p in c._procesos]}, "
            f"after pendientes {app.raiz.tk.call('after', 'info')}")


def esperar(app, condicion):
    limite = time.monotonic() + PLAZO_S
    while not condicion():
        assert time.monotonic() < limite, f"sin respuesta; estado {app.estado}; {diagnostico(app)}"
        app.raiz.update()
        time.sleep(0.001)


def terminar(app):
    esperar(app, lambda: not app.ocupada)


# --- formulario y comparación, sin ventana ---

def test_formulario_valido_acepta_coma_decimal(textos):
    config = leer_parametros(textos, cargar_caso(CASO), MULTIPROCESO)
    assert (config.dias, config.trabajadores, config.probabilidad_incidente) == (1000, 2, 0.10)


@pytest.mark.parametrize("clave,valor", [
    ("dias", "0"), ("dias", "abc"), ("dias", ""), ("dias", "10.5"), ("semilla_base", "-1"),
    ("trabajadores", "0"), ("trabajadores", "-1"), ("trabajadores", "5000"), ("tamano_lote", "0"),
    ("probabilidad_incidente", "1,5"), ("probabilidad_incidente", "nan"), ("probabilidad_incidente", "x"),
    ("demora_incidente_minutos", "-5"),
])
def test_formulario_invalido(textos, clave, valor):
    textos[clave] = valor
    with pytest.raises(ErrorConfiguracion):
        leer_parametros(textos, cargar_caso(CASO), MULTIPROCESO)


def test_demasiados_lotes(textos):
    textos.update(dias=str(MAX_LOTES), tamano_lote="1")
    assert leer_parametros(textos, cargar_caso(CASO), MULTIPROCESO).dias == MAX_LOTES
    textos["dias"] = str(MAX_LOTES + 1)
    with pytest.raises(ErrorConfiguracion, match="lotes"):
        leer_parametros(textos, cargar_caso(CASO), MULTIPROCESO)


def test_trabajadores_no_aplica_en_secuencial(textos):
    textos["trabajadores"] = ""
    assert leer_parametros(textos, cargar_caso(CASO), SECUENCIAL).dias == 1000


def test_comparar_solo_corridas_equivalentes():
    config = cargar_caso(CASO).con(dias=10)
    acumulador = ejecutar_secuencial(config)
    secuencial = Corrida(SECUENCIAL, config, acumulador, 2.0)
    multi = Corrida(MULTIPROCESO, config.con(trabajadores=2, tamano_lote=5), acumulador, 1.0)
    texto = comparar(secuencial, multi)
    assert "S = 2,00" in texto and "E = 1,00" in texto and "idénticos" in texto
    assert "DISTINTOS" in comparar(secuencial, Corrida(MULTIPROCESO, multi.config, Acumulador(), 1.0))
    otra = Corrida(MULTIPROCESO, config.con(semilla_base=1), acumulador, 1.0)
    assert comparar(secuencial, otra).startswith("No comparables")
    assert comparar(secuencial, None).startswith("Completa")


# --- ventana real ---

def test_ambos_modos_dan_lo_mismo_que_la_referencia(crear):
    app = crear(dias=2350, tamano_lote=100)
    app.boton_secuencial.invoke()
    terminar(app)
    assert app.estado == "completada"
    app.boton_multiproceso.invoke()
    assert len(app.texto_pids.get().split(", ")) == 2
    terminar(app)
    assert app.estado == "completada"
    referencia = ejecutar_secuencial(app.config)
    assert app.ultimas[SECUENCIAL].acumulador == app.ultimas[MULTIPROCESO].acumulador == referencia
    assert "idénticos" in app.texto_comparacion.get()
    assert len(app.tabla_resultados.get_children()) == 8
    assert multiprocessing.active_children() == []


def test_no_permite_doble_ejecucion(crear):
    app = crear(dias=200_000)
    app.boton_secuencial.invoke()
    primero = app._secuencial
    assert app.boton_secuencial.instate(["disabled"]) and app.boton_multiproceso.instate(["disabled"])
    assert all(e.instate(["disabled"]) for e in app.entradas.values())
    app.iniciar_multiproceso()  # aunque se llame directo
    assert app._secuencial is primero and app._coordinador is None
    app.boton_cancelar.invoke()
    terminar(app)
    assert app.estado == "cancelada" and app.boton_secuencial.instate(["!disabled"])


@pytest.mark.parametrize("boton", ["boton_secuencial", "boton_multiproceso"])
def test_cancelar_no_concluye_ni_compara(crear, boton):
    app = crear(dias=2_000_000)
    getattr(app, boton).invoke()
    esperar(app, lambda: app.progreso["value"] > 0)
    app.boton_cancelar.invoke()
    assert app.estado == "cancelando"
    terminar(app)
    assert app.estado == "cancelada" and app.ultimas == {}
    filas = [app.tabla_resultados.item(i, "values") for i in app.tabla_resultados.get_children()]
    assert "no se evalúa" in filas[-1][1]
    assert multiprocessing.active_children() == []


@pytest.mark.parametrize("boton", ["boton_secuencial", "boton_multiproceso"])
def test_la_ventana_responde_mientras_calcula(crear, boton):
    """Un latido cada 10 ms no debe atrasarse: si se atrasa, la ventana está congelada."""
    app = crear(dias=100_000)
    latidos = []

    def latir():
        latidos.append(time.perf_counter())
        app.raiz.after(10, latir)

    getattr(app, boton).invoke()
    latir()
    terminar(app)
    assert app.estado == "completada" and len(latidos) > 10
    assert max(b - a for a, b in zip(latidos, latidos[1:])) < 0.5


def test_parametro_invalido_no_inicia_y_se_puede_corregir(crear):
    app = crear(dias=0)
    app.boton_multiproceso.invoke()
    assert "días" in app.texto_error.get() and app.estado == "listo" and app._coordinador is None
    app.textos["dias"].set("50")
    app.boton_secuencial.invoke()
    terminar(app)
    assert app.texto_error.get() == "" and app.estado == "completada"


@pytest.mark.parametrize("contenido", [None, "{roto", "{}"])
def test_caso_ausente_o_mal_formado(crear, tmp_path, contenido):
    ruta = tmp_path / "caso.json"
    if contenido is not None:
        ruta.write_text(contenido, encoding="utf-8")
    app = crear(str(ruta))
    assert app.texto_error.get()
    assert app.boton_secuencial.instate(["disabled"]) and app.boton_multiproceso.instate(["disabled"])


def test_cerrar_la_ventana_con_trabajadores_vivos(crear):
    app = crear(dias=3_000_000)
    app.boton_multiproceso.invoke()
    esperar(app, lambda: app.progreso["value"] > 0)
    assert len(multiprocessing.active_children()) == 2
    app.cerrar()
    assert multiprocessing.active_children() == []
    with pytest.raises(tk.TclError):
        app.raiz.winfo_exists()


@pytest.mark.parametrize("falso,texto", [
    (trabajadores_falsos.lanza_excepcion, "código de salida 1"),
    (trabajadores_falsos.muere_sin_avisar, "código de salida 3"),
])
def test_fallo_de_un_trabajador_se_informa(crear, monkeypatch, falso, texto):
    class CoordinadorConFallo(modulo_app.CoordinadorMultiproceso):
        def __init__(self, config):
            super().__init__(config)
            self._objetivo = falso

    monkeypatch.setattr(modulo_app, "CoordinadorMultiproceso", CoordinadorConFallo)
    app = crear(dias=1000)
    app.boton_multiproceso.invoke()
    terminar(app)
    assert app.estado == "error" and texto in app.texto_error.get()
    assert app.ultimas == {} and multiprocessing.active_children() == []


def test_mensaje_de_error_resume_el_traceback(crear):
    app = crear()
    app._mostrar_fallo("Trabajador 7 falló en el lote 3:\nTraceback (most recent call last):\n  ...\nValueError: roto\n")
    assert app.texto_error.get() == "Trabajador 7 falló en el lote 3: ValueError: roto"


def test_error_inesperado_desbloquea_la_ventana(crear, monkeypatch):
    app = crear(dias=100_000)
    app.boton_multiproceso.invoke()
    monkeypatch.setattr(app._coordinador, "sondear", lambda: 1 / 0)
    terminar(app)
    assert app.estado == "error" and "inesperado" in app.texto_error.get()
    assert app.boton_secuencial.instate(["!disabled"])


@pytest.mark.skipif(sys.platform != "darwin", reason="App Nap solo existe en macOS")
def test_macos_no_frena_la_ventana(crear):
    from distribucion.gui import macos
    crear()
    assert macos._actividad is not None

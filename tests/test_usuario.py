"""Bloque 3: recorrido de lo que puede hacer un usuario, con clics y teclado sobre la ventana real."""
import itertools
import multiprocessing
import os
import random
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from distribucion.__main__ import main
from distribucion.gui.formulario import CAMPOS, MULTIPROCESO, SECUENCIAL
from distribucion.limites import MAX_LOTES, MAX_TRABAJADORES
from distribucion.secuencial import ejecutar_secuencial
from test_gui import crear, esperar, terminar, tk  # noqa: F401  (crear es un fixture)

RAIZ = Path(__file__).resolve().parents[1]
MODOS = (SECUENCIAL, MULTIPROCESO)
FINALES = {"completada", "cancelada"}


def grupo_vacio(grupo, plazo=5.0):
    """El resource_tracker sale justo después del principal; mientras tanto macOS responde EPERM."""
    limite = time.monotonic() + plazo
    while time.monotonic() < limite:
        try:
            os.killpg(grupo, 0)
        except ProcessLookupError:
            return True
        except PermissionError:
            pass
        time.sleep(0.05)
    return False


def clic(app, boton):
    """Clic de ratón sobre el centro del botón; a diferencia de invoke(), pasa por los eventos de Tk."""
    app.raiz.update()
    x, y = boton.winfo_width() // 2, boton.winfo_height() // 2
    boton.event_generate("<Enter>", x=x, y=y)
    boton.event_generate("<ButtonPress-1>", x=x, y=y)
    boton.event_generate("<ButtonRelease-1>", x=x, y=y)


def boton_de(app, modo):
    return app.boton_secuencial if modo == SECUENCIAL else app.boton_multiproceso


def escribir(app, clave, texto):
    entrada = app.entradas[clave]
    entrada.delete(0, "end")
    entrada.insert(0, texto)


def resultados(app):
    return [app.tabla_resultados.item(i, "values") for i in app.tabla_resultados.get_children()]


# --- cada campo, con valores válidos e inválidos, en los dos modos ---

VALIDOS = {
    "dias": ["1", "7", "100", "101", " 50 ", "+5", "007"],
    "semilla_base": ["0", "1", "999999999999999"],
    "trabajadores": ["1", "2", "3", "8"],
    "tamano_lote": ["1", "7", "100", "999999999999999"],
    "probabilidad_incidente": ["0", "1", "0.5", "0,5", ".25", "1e-3", "1.0"],
    "demora_incidente_minutos": ["0", "1", "500", "999999999"],
}
BASURA = ["", "   ", "abc", "12a", "1 000", "1.000,5", "--5", "0x10", "1_000", "٣", "²", "😀", "5\n6", "None"]
INVALIDOS = {
    "dias": ["0", "-1", "1.5", "1e3", "9" * 30],
    "semilla_base": ["-1", "1.5"],
    "trabajadores": ["0", "-1", "1.5", str(MAX_TRABAJADORES + 1), "999999"],
    "tamano_lote": ["0", "-1", "1.5"],
    "probabilidad_incidente": ["-0.1", "1.0001", "nan", "inf", "-inf", "50%"],
    "demora_incidente_minutos": ["-1", "1.5"],
}


@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("clave", CAMPOS)
def test_valores_validos_de_cada_campo(crear, clave, modo):
    app = crear(dias=60)
    for texto in VALIDOS[clave]:
        escribir(app, clave, texto)
        clic(app, boton_de(app, modo))
        terminar(app)
        assert app.estado == "completada" and app.texto_error.get() == "", (clave, texto, app.texto_error.get())
        assert app.ultimas[modo].acumulador == ejecutar_secuencial(app.config), (clave, texto)


@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("clave", CAMPOS)
def test_valores_invalidos_de_cada_campo(crear, clave, modo):
    app = crear(dias=60)
    if clave == "trabajadores" and modo == SECUENCIAL:
        pytest.skip("no aplica: el secuencial ignora este campo")
    for texto in INVALIDOS[clave] + BASURA:
        escribir(app, clave, texto)
        clic(app, boton_de(app, modo))
        assert app.estado == "listo" and app.texto_error.get(), (clave, texto)
        assert app.boton_secuencial.instate(["!disabled"]), "debe poder corregir"


def test_combinaciones_de_extremos(crear):
    app = crear()
    for dias, trabajadores, lote, p, demora in itertools.product(("1", "23"), ("1", "5"), ("1", "10"), ("0", "1"), ("0", "20")):
        for clave, texto in zip(("dias", "trabajadores", "tamano_lote", "probabilidad_incidente",
                                 "demora_incidente_minutos"), (dias, trabajadores, lote, p, demora)):
            escribir(app, clave, texto)
        for modo in MODOS:
            clic(app, boton_de(app, modo))
            terminar(app)
            assert app.estado == "completada"
        assert "idénticos" in app.texto_comparacion.get()


# --- botones en cada estado ---

def test_cancelar_sin_nada_corriendo_no_hace_nada(crear):
    app = crear()
    clic(app, app.boton_cancelar)
    assert app.estado == "listo"


@pytest.mark.parametrize("modo", MODOS)
def test_clics_repetidos_al_ejecutar_y_al_cancelar(crear, modo):
    app = crear(dias=2_000_000)
    for _ in range(5):
        clic(app, boton_de(app, modo))
        clic(app, app.boton_secuencial)
        clic(app, app.boton_multiproceso)
    assert app.modo == modo and len(multiprocessing.active_children()) == (2 if modo == MULTIPROCESO else 0)
    for _ in range(5):
        clic(app, app.boton_cancelar)
    terminar(app)
    assert app.estado == "cancelada"


@pytest.mark.parametrize("modo", MODOS)
def test_no_se_puede_escribir_mientras_corre(crear, modo):
    app = crear(dias=2_000_000)
    app.boton_secuencial.invoke() if modo == SECUENCIAL else app.boton_multiproceso.invoke()
    app.entradas["dias"].focus_force()
    app.entradas["dias"].event_generate("<Key>", keysym="9")
    app.raiz.update()
    assert app.textos["dias"].get() == "2000000"
    app.cancelar()
    terminar(app)


@pytest.mark.parametrize("modo", MODOS)
def test_cancelar_en_cualquier_momento(crear, modo):
    """Desde el instante del arranque hasta casi el final; luego siempre se puede volver a ejecutar."""
    app = crear(dias=30_000)
    for espera in (0, 0.01, 0.05, 0.1, 0.2, 0.3, 0.5):
        clic(app, boton_de(app, modo))
        limite = time.monotonic() + espera
        while time.monotonic() < limite and app.ocupada:
            app.raiz.update()
        app.cancelar()
        terminar(app)
        assert app.estado in FINALES
        completa = app.estado == "completada"
        assert ("no se evalúa" in resultados(app)[-1][1]) != completa
        assert multiprocessing.active_children() == []
    clic(app, boton_de(app, modo))
    terminar(app)
    assert app.estado == "completada"


@pytest.mark.parametrize("orden", list(itertools.product(MODOS, MODOS, MODOS)))
def test_cualquier_orden_de_ejecucion(crear, orden):
    app = crear(dias=500)
    for modo in orden:
        clic(app, boton_de(app, modo))
        terminar(app)
        assert app.estado == "completada" and app.texto_modo.get().startswith(modo)
    assert set(app.ultimas) == set(orden)
    assert len(app.tabla_comparacion.get_children()) == len(set(orden))


@pytest.mark.parametrize("clave,valor,comparable", [
    ("dias", "600", False), ("semilla_base", "7", False), ("probabilidad_incidente", "0.2", False),
    ("demora_incidente_minutos", "5", False), ("trabajadores", "3", True), ("tamano_lote", "33", True),
])
def test_cambiar_un_parametro_entre_corridas(crear, clave, valor, comparable):
    app = crear(dias=500)
    clic(app, app.boton_secuencial)
    terminar(app)
    escribir(app, clave, valor)
    clic(app, app.boton_multiproceso)
    terminar(app)
    assert ("idénticos" in app.texto_comparacion.get()) == comparable
    assert ("No comparables" in app.texto_comparacion.get()) != comparable


def test_cancelar_conserva_la_comparacion_anterior(crear):
    app = crear(dias=500)
    for modo in MODOS:
        clic(app, boton_de(app, modo))
        terminar(app)
    antes = app.texto_comparacion.get()
    escribir(app, "dias", "2000000")
    clic(app, app.boton_multiproceso)
    app.cancelar()
    terminar(app)
    assert app.texto_comparacion.get() == antes


# --- teclado y ventana ---

def test_teclado_tab_y_espacio(crear):
    app = crear(dias=100)
    app.raiz.focus_force()
    app.entradas["dias"].focus_force()
    app.raiz.update()
    recorrido, actual = [], app.entradas["dias"]
    for _ in range(8):
        recorrido.append(actual)
        actual = actual.tk_focusNext()
    assert recorrido[:6] == list(app.entradas.values())
    app.boton_secuencial.focus_force()
    app.boton_secuencial.event_generate("<KeyPress-space>")
    app.boton_secuencial.event_generate("<KeyRelease-space>")
    terminar(app)
    assert app.estado == "completada"


@pytest.mark.parametrize("modo", MODOS)
def test_minimizar_restaurar_y_redimensionar(crear, modo):
    app = crear(dias=60_000)
    clic(app, boton_de(app, modo))
    for accion in (app.raiz.iconify, app.raiz.deiconify, lambda: app.raiz.geometry("300x200"),
                   lambda: app.raiz.geometry("1500x900")):
        accion()
        app.raiz.update()
    terminar(app)
    assert app.estado == "completada"


# --- cerrar la ventana en cada estado ---

@pytest.mark.parametrize("momento", ["listo", "recien_iniciada", "a_medias", "cancelando", "completada", "con_error"])
@pytest.mark.parametrize("modo", MODOS)
def test_cerrar_en_cada_estado(crear, modo, momento):
    app = crear(dias=500 if momento == "completada" else 3_000_000)
    if momento == "con_error":
        escribir(app, "dias", "x")
    if momento != "listo":
        boton_de(app, modo).invoke()
    if momento in ("a_medias", "cancelando"):
        esperar(app, lambda: app.progreso["value"] > 0)
    if momento == "cancelando":
        app.cancelar()
    if momento == "completada":
        terminar(app)
    inicio = time.perf_counter()
    app.raiz.tk.eval(app.raiz.protocol("WM_DELETE_WINDOW"))  # lo mismo que pulsar la X
    assert time.perf_counter() - inicio < 2
    assert multiprocessing.active_children() == []
    with pytest.raises(tk.TclError):
        app.raiz.winfo_exists()


# --- situaciones extremas ---

@pytest.mark.parametrize("cuantos", [1, 2])
def test_matar_trabajadores_desde_fuera(crear, cuantos):
    """Administrador de actividades o `kill -9`: la ventana debe avisar y quedar utilizable."""
    app = crear(dias=3_000_000)
    clic(app, app.boton_multiproceso)
    esperar(app, lambda: app.progreso["value"] > 0)
    for pid in app._coordinador.pids[:cuantos]:
        os.kill(pid, signal.SIGKILL)
    peor = 0.0
    while app.ocupada:
        inicio = time.perf_counter()
        app.raiz.update()
        peor = max(peor, time.perf_counter() - inicio)
    assert peor < 1, "la ventana no debe congelarse mientras cierra a los demás"
    assert app.estado == "error" and "terminó sin avisar" in app.texto_error.get()
    assert multiprocessing.active_children() == []
    escribir(app, "dias", "500")
    clic(app, app.boton_multiproceso)
    terminar(app)
    assert app.estado == "completada" and app.texto_error.get() == ""


@pytest.mark.parametrize("dias,trabajadores,lote", [
    (MAX_LOTES, 2, 1), (64, MAX_TRABAJADORES, 1), (1, MAX_TRABAJADORES, 100), (200_000, 2, 200_000)])
def test_topes_admitidos(crear, dias, trabajadores, lote):
    app = crear(dias=dias, trabajadores=trabajadores, tamano_lote=lote)
    inicio = time.perf_counter()
    app.boton_multiproceso.invoke()
    assert time.perf_counter() - inicio < 2, "la ventana no debe congelarse al arrancar"
    terminar(app)
    assert app.estado == "completada" and app.ultimas[MULTIPROCESO].acumulador.jornadas == dias


def test_muchos_trabajadores_no_deforman_la_ventana(crear):
    app = crear(dias=64, trabajadores=MAX_TRABAJADORES, tamano_lote=1)
    app.raiz.update()
    alto = app.raiz.winfo_reqheight()
    app.boton_multiproceso.invoke()
    assert app.texto_pids.get().endswith("y 56 más")
    terminar(app)
    app.raiz.update()
    assert app.raiz.winfo_reqheight() <= alto + 40


GUION_SIN_RECURSOS = """
import multiprocessing, sys
from distribucion.__main__ import RUTA_JSON_POR_DEFECTO, main

def limitar():
    clase = multiprocessing.get_context("spawn").Process
    original, creados = clase.start, []
    def start(proceso):
        creados.append(proceso)
        if len(creados) == 3:
            raise OSError("Resource temporarily unavailable")
        original(proceso)
    clase.start = start

if __name__ == "__main__":
    limitar()
    if sys.argv[1] == "terminal":
        assert main(["multiproceso", "--dias", "3000000", "--trabajadores", "4"]) == 1
    else:
        from distribucion.gui.app import AplicacionDistribucion
        app = AplicacionDistribucion(RUTA_JSON_POR_DEFECTO)
        app.textos["dias"].set("3000000"); app.textos["trabajadores"].set("4")
        app.boton_multiproceso.invoke()
        assert app.estado == "error" and "No se pudieron crear" in app.texto_error.get()
        assert multiprocessing.active_children() == []
        app.textos["dias"].set("500"); app.boton_multiproceso.invoke()
        while app.ocupada:
            app.raiz.update()
        assert app.estado == "completada"
        app.cerrar()
"""


@pytest.mark.parametrize("donde", ["terminal", "ventana"])
def test_el_sistema_no_deja_crear_todos_los_procesos(crear, tmp_path, donde):
    """En un proceso aparte: además de avisar, el programa tiene que poder terminar."""
    crear().cerrar()  # omite la prueba si no hay pantalla
    guion = tmp_path / "guion.py"
    guion.write_text(GUION_SIN_RECURSOS, encoding="utf-8")
    r = subprocess.run([sys.executable, str(guion), donde], capture_output=True, text=True, timeout=30,
                       env={**os.environ, "PYTHONPATH": str(RAIZ / "src")})
    assert r.returncode == 0 and "Traceback" not in r.stderr, r.stderr


def test_cerrar_dos_veces(crear):
    app = crear(dias=3_000_000)
    app.boton_multiproceso.invoke()
    app.cerrar()
    app.cerrar()


def test_dos_ventanas_a_la_vez(crear):
    una, otra = crear(dias=40_000), crear(dias=40_000)
    una.boton_multiproceso.invoke()
    otra.boton_multiproceso.invoke()
    while una.ocupada or otra.ocupada:
        una.raiz.update()
        otra.raiz.update()
    assert una.estado == otra.estado == "completada"
    assert una.ultimas[MULTIPROCESO].acumulador == otra.ultimas[MULTIPROCESO].acumulador


@pytest.mark.parametrize("semilla", range(4))
def test_usuario_al_azar(crear, semilla):
    """150 acciones al azar; nunca debe quedar bloqueada, con error inesperado ni con procesos de más."""
    azar = random.Random(semilla)
    app = crear(dias=300)
    for _ in range(150):
        accion = azar.choice(["secuencial", "multiproceso", "cancelar", "escribir", "escribir", "esperar", "terminar"])
        if accion == "escribir" and not app.ocupada:
            clave = azar.choice(list(CAMPOS))
            buenos = {**VALIDOS, "dias": ["1", "300", "20000"], "tamano_lote": ["7", "100"]}[clave]
            escribir(app, clave, azar.choice(buenos * 3 + INVALIDOS[clave] + BASURA))
        elif accion in MODOS:
            clic(app, boton_de(app, accion))
        elif accion == "cancelar":
            clic(app, app.boton_cancelar)
        elif accion == "terminar":
            terminar(app)
        else:
            app.raiz.update()
        assert app.estado != "error" and "inesperado" not in app.texto_error.get()
        assert len(multiprocessing.active_children()) <= 8
    terminar(app)
    for clave, texto in (("dias", "500"), ("semilla_base", "2026"), ("trabajadores", "2"), ("tamano_lote", "100"),
                         ("probabilidad_incidente", "0.1"), ("demora_incidente_minutos", "20")):
        escribir(app, clave, texto)
    clic(app, app.boton_multiproceso)
    terminar(app)
    assert app.estado == "completada"


# --- terminal ---

@pytest.mark.parametrize("opcion,buenos,malos", [
    ("--dias", ["1", "101"], ["0", "-1", "abc", "1.5", ""]),
    ("--semilla", ["0", "999999999999"], ["-1", "x"]),
    ("--lote", ["1", "1000"], ["0", "-1", "x"]),
    ("--probabilidad", ["0", "1", "0.5"], ["-0.1", "1.1", "nan", "inf", "0,5"]),
    ("--demora", ["0", "500"], ["-1", "1.5"]),
    ("--trabajadores", ["1", "3"], ["0", "-1", "65", "x"]),
])
@pytest.mark.parametrize("modo", MODOS)
def test_opciones_de_la_terminal(capsys, modo, opcion, buenos, malos):
    if opcion == "--trabajadores" and modo == SECUENCIAL:
        pytest.skip("no existe en secuencial")

    def correr(valor):
        base = [] if opcion == "--dias" else ["--dias", "50"]
        try:
            return main([modo, *base, f"{opcion}={valor}"])
        except SystemExit as salida:  # argparse rechaza tipos equivocados
            return salida.code

    assert [correr(v) for v in buenos] == [0] * len(buenos)
    assert [correr(v) for v in malos] == [2] * len(malos)
    assert "Traceback" not in capsys.readouterr().err


@pytest.mark.parametrize("argumentos,codigo", [
    ([], 2), (["otra"], 2), (["-h"], 0), (["secuencial", "-h"], 0), (["secuencial", "--trabajadores", "2"], 2),
    (["--caso", "no_existe.json", "experimentos", "--salida", "nuevo.csv"], 2),
    (["--caso", ".", "secuencial"], 2),
])
def test_ordenes_desde_un_proceso_real(tmp_path, argumentos, codigo):
    r = subprocess.run([sys.executable, "-m", "distribucion", *argumentos], cwd=tmp_path, capture_output=True,
                       text=True, timeout=60, env={**os.environ, "PYTHONPATH": str(RAIZ / "src")})
    assert r.returncode == codigo and "Traceback" not in r.stderr
    assert list(tmp_path.iterdir()) == [], "una orden rechazada no debe dejar archivos"


@pytest.mark.skipif(sys.platform == "win32", reason="señales POSIX")
@pytest.mark.parametrize("corriendo", [False, True])
def test_ctrl_c_con_la_ventana_abierta(tmp_path, corriendo):
    orden = ["-m", "distribucion", "gui"]
    if corriendo:
        guion = tmp_path / "abrir.py"
        guion.write_text(
            "from distribucion.__main__ import RUTA_JSON_POR_DEFECTO\n"
            "from distribucion.gui.app import AplicacionDistribucion\n"
            "if __name__ == '__main__':\n"
            "    app = AplicacionDistribucion(RUTA_JSON_POR_DEFECTO)\n"
            "    app.textos['dias'].set('3000000')\n"
            "    app.raiz.after(100, app.iniciar_multiproceso)\n"
            "    app.ejecutar()\n", encoding="utf-8")
        orden = [str(guion)]
    proceso = subprocess.Popen([sys.executable, *orden], cwd=tmp_path, start_new_session=True,
                               env={**os.environ, "PYTHONPATH": str(RAIZ / "src")},
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(2)
    if proceso.poll() is not None:
        pytest.skip("sin pantalla")
    os.killpg(proceso.pid, signal.SIGINT)
    try:
        _, errores = proceso.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(proceso.pid, signal.SIGKILL)
        proceso.communicate()
        pytest.fail("Ctrl+C no cierra la ventana")
    assert errores == ""
    assert grupo_vacio(proceso.pid), "quedaron procesos del grupo vivos"

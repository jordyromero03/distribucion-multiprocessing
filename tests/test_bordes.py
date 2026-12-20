"""Validación 4 (Jordy): probabilidades extremas, cancelación, errores, entrada inválida y cierre."""
import json
import multiprocessing
import threading
import time
from threading import Event

import pytest

from distribucion.configuracion import ErrorConfiguracion, cargar_caso
from distribucion.modelo import Parada, Ruta
from distribucion.multiproceso import coordinador as modulo
from distribucion.multiproceso.coordinador import (
    CANCELADA, COMPLETADA, ERROR, EJECUTANDO, CoordinadorMultiproceso, ErrorMultiproceso,
    ejecutar_multiproceso)
from distribucion.secuencial import ejecutar_secuencial
from distribucion.simulador import SimuladorJornada

import trabajadores_falsos as falsos

PLAZO_S = 30


@pytest.fixture
def caso(ruta_caso):
    return cargar_caso(ruta_caso)


def caso_fijo(caso, probabilidad, demora):
    """6 paradas de 10 min de viaje + 10 de descarga, sin azar en los tiempos."""
    paradas = tuple(Parada(f"R{i}", "DEP" if i == 0 else f"R{i - 1}", 10, 10) for i in range(6))
    return caso.con(rutas=(Ruta("V1", paradas),), descarga_min_minutos=10, descarga_max_minutos=10,
                    probabilidad_incidente=probabilidad, demora_incidente_minutos=demora, dias=1)


def test_probabilidad_0_no_agrega_demora_de_incidente(caso):
    r = SimuladorJornada(caso_fijo(caso, 0, 500)).simular(0)  # demora enorme que no debe aplicarse
    assert r.tardias_por_vehiculo["V1"] == 0 and r.retraso_total_min == 0


def test_probabilidad_1_agrega_la_demora_en_cada_parada(caso):
    # parada k llega a 480 + k × (20 + 21): la 6.ª a las 726 → 6 min tarde; la 5.ª a las 685 → puntual
    r = SimuladorJornada(caso_fijo(caso, 1, 21)).simular(0)
    assert r.puntuales_por_vehiculo["V1"] == 5
    assert r.tardias_por_vehiculo["V1"] == 1 and r.retraso_total_min == 6


def test_probabilidades_extremas_iguales_en_secuencial_y_multiproceso(caso):
    for p in (0, 1):
        config = caso.con(dias=300, tamano_lote=50, trabajadores=2, probabilidad_incidente=p)
        assert ejecutar_multiproceso(config).a_dict() == ejecutar_secuencial(config).a_dict()


def esperar_estado(coordinador, finales, plazo=PLAZO_S):
    limite = time.monotonic() + plazo
    while time.monotonic() < limite:
        coordinador.esperar()
        estado = coordinador.sondear()
        if estado.estado in finales:
            return estado
    pytest.fail(f"no llegó a {finales} en {plazo} s")


def test_cancelar_a_mitad_deja_estado_cancelada_y_jornadas_completas(caso):
    config = caso.con(dias=400_000, tamano_lote=100, trabajadores=2)
    c = CoordinadorMultiproceso(config)
    c.iniciar()
    try:
        limite = time.monotonic() + PLAZO_S
        while c.sondear().dias_completados == 0:  # esperar a que los trabajadores estén produciendo
            assert time.monotonic() < limite, "los trabajadores no produjeron nada"
            c.esperar()
        c.cancelar()
        estado = esperar_estado(c, {CANCELADA, COMPLETADA})
    finally:
        c.cerrar()
    assert estado.estado == CANCELADA
    assert 0 < c.acumulador.jornadas < config.dias
    # solo jornadas completas: el acumulado coincide con simular exactamente esos días
    esperado = sum(f - i for i, f in c.acumulador.rangos)
    assert esperado == c.acumulador.jornadas
    assert c.acumulador.entregas == 12 * c.acumulador.jornadas
    assert multiprocessing.active_children() == []


def test_cancelar_desde_ejecutar_multiproceso_devuelve_lo_completado(caso):
    """La señal de cancelación sale de otro hilo de la prueba (como el botón de la GUI)."""
    cancelar = Event()
    config = caso.con(dias=2_000_000, tamano_lote=100, trabajadores=2)  # ≈ 12 s en un núcleo: no termina sola
    disparador = threading.Timer(0.5, cancelar.set)
    disparador.start()
    try:
        acumulado = ejecutar_multiproceso(config, cancelar)
    finally:
        disparador.cancel()
    assert acumulado.jornadas < config.dias
    assert acumulado.entregas == 12 * acumulado.jornadas
    assert multiprocessing.active_children() == []


def test_json_ausente_o_invalido_lanza_error_configuracion(tmp_path, ruta_caso):
    with pytest.raises(ErrorConfiguracion):
        cargar_caso(str(tmp_path / "no_existe.json"))
    roto = tmp_path / "roto.json"
    roto.write_text("{no es json")
    with pytest.raises(ErrorConfiguracion):
        cargar_caso(str(roto))
    datos = json.load(open(ruta_caso))
    datos.pop("rutas")
    sin_rutas = tmp_path / "sin_rutas.json"
    sin_rutas.write_text(json.dumps(datos))
    with pytest.raises(ErrorConfiguracion):
        cargar_caso(str(sin_rutas))


@pytest.mark.parametrize("cambio", [
    {"dias": 0}, {"semilla_base": -1}, {"trabajadores": 0}, {"tamano_lote": 0},
    {"demora_incidente_minutos": -5}, {"probabilidad_incidente": 1.5}, {"probabilidad_incidente": -0.1},
])
def test_parametros_invalidos_se_rechazan(caso, cambio):
    with pytest.raises(ErrorConfiguracion):
        caso.con(**cambio)


@pytest.mark.parametrize("objetivo", [falsos.lanza_excepcion, falsos.muere_sin_avisar])
def test_fallo_de_un_trabajador_deja_estado_error_y_no_reintenta(caso, objetivo):
    config = caso.con(dias=1_000, tamano_lote=100, trabajadores=2)
    c = CoordinadorMultiproceso(config)
    c._objetivo = objetivo
    c.iniciar()
    try:
        estado = esperar_estado(c, {ERROR})
    finally:
        c.cerrar()
    assert estado.mensaje_error
    assert multiprocessing.active_children() == []


def test_salida_sin_cubrir_todos_los_dias_es_error_por_faltantes(caso):
    c = CoordinadorMultiproceso(caso.con(dias=500, tamano_lote=100, trabajadores=1))
    c._objetivo = falsos.termina_sin_hacer_nada
    c.iniciar()
    try:
        estado = esperar_estado(c, {ERROR})
    finally:
        c.cerrar()
    assert "faltan" in estado.mensaje_error


def test_ejecutar_multiproceso_propaga_el_error(caso, monkeypatch):
    monkeypatch.setattr(modulo, "trabajar", falsos.lanza_excepcion)
    with pytest.raises(ErrorMultiproceso):
        ejecutar_multiproceso(caso.con(dias=300, tamano_lote=100, trabajadores=2))
    assert multiprocessing.active_children() == []


def test_cerrar_con_trabajadores_vivos_no_deja_procesos(caso):
    """Equivale a cerrar la ventana en plena ejecución."""
    c = CoordinadorMultiproceso(caso.con(dias=400_000, tamano_lote=100, trabajadores=2))
    c.iniciar()
    assert c.sondear().estado == EJECUTANDO and len(c.pids) == 2
    c.cerrar()
    assert multiprocessing.active_children() == []


@pytest.mark.parametrize("trabajadores", [1, 2])
def test_no_quedan_procesos_vivos_tras_completar(caso, trabajadores):
    ejecutar_multiproceso(caso.con(dias=2_000, trabajadores=trabajadores))
    assert multiprocessing.active_children() == []


def test_sondeo_con_tope_pequeno_no_declara_proceso_caido(caso, monkeypatch):
    """Si el tope por sondeo corta la lectura antes del FIN de un trabajador ya terminado, no es un fallo."""
    monkeypatch.setattr(modulo, "MENSAJES_POR_SONDEO", 2)
    config = caso.con(dias=3_000, tamano_lote=10, trabajadores=2)
    c = CoordinadorMultiproceso(config)
    c.iniciar()
    try:
        estado = esperar_estado(c, {COMPLETADA, ERROR, CANCELADA})
    finally:
        c.cerrar()
    assert estado.estado == COMPLETADA, estado.mensaje_error
    assert c.acumulador.rangos == [(0, config.dias)]


def test_gui_lenta_que_sondea_tarde_completa_sin_error(caso):
    """Los resultados se acumulan mientras nadie sondea (los trabajadores esperan en el pipe lleno)."""
    config = caso.con(dias=30_000, tamano_lote=10, trabajadores=2)
    c = CoordinadorMultiproceso(config)
    c.iniciar()
    try:
        time.sleep(1.5)
        estado = esperar_estado(c, {COMPLETADA, ERROR, CANCELADA})
    finally:
        c.cerrar()
    assert estado.estado == COMPLETADA, estado.mensaje_error
    assert c.acumulador.rangos == [(0, config.dias)]


def test_json_con_codificacion_invalida_lanza_error_configuracion(tmp_path):
    archivo = tmp_path / "latin1.json"
    archivo.write_bytes('{"descripcion": "Cuenca ñ"}'.encode("latin-1"))
    with pytest.raises(ErrorConfiguracion):
        cargar_caso(str(archivo))


GUION_MATAR = """
import os, signal, sys, time
from distribucion.configuracion import cargar_caso
from distribucion.multiproceso.coordinador import CoordinadorMultiproceso

if __name__ == "__main__":
    caso = cargar_caso(sys.argv[1]).con(dias=3_000_000, tamano_lote=100, trabajadores=2)
    for vuelta in range(6):
        c = CoordinadorMultiproceso(caso)
        c.iniciar()
        while c.sondear().dias_completados == 0:
            c.esperar()
        os.kill(c.pids[0], signal.SIGKILL)  # muere en cualquier punto, quizá con un candado tomado
        if vuelta % 2:
            c.cancelar()  # antes de que el principal sepa que murió
        while c.sondear().estado == "ejecutando":
            c.esperar()
        c.cerrar()
        assert c.estado in ("error", "cancelada"), c.estado
    print("ok")
"""


def test_matar_un_trabajador_nunca_bloquea_al_principal(tmp_path, ruta_caso):
    """En un proceso aparte: si el principal se bloquea, la prueba falla por tiempo en vez de colgarse."""
    import os
    import subprocess
    import sys
    from pathlib import Path
    guion = tmp_path / "matar.py"
    guion.write_text(GUION_MATAR, encoding="utf-8")
    r = subprocess.run([sys.executable, str(guion), ruta_caso], capture_output=True, text=True, timeout=150,
                       env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")})
    assert r.stdout.strip() == "ok", r.stderr[-2000:]

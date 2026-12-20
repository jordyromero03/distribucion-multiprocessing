"""Validación 3 (Jordy): días no divisible por el lote."""
import multiprocessing
import time

import pytest

from distribucion.configuracion import cargar_caso
from distribucion.multiproceso import coordinador as modulo
from distribucion.multiproceso.coordinador import COMPLETADA, EJECUTANDO, CoordinadorMultiproceso, ejecutar_multiproceso
from distribucion.multiproceso.mensajes import dividir_en_lotes

import trabajadores_falsos as falsos


def test_23_dias_lote_10_da_tres_lotes_con_el_ultimo_de_3():
    assert dividir_en_lotes(23, 10) == [(0, 0, 10), (1, 10, 20), (2, 20, 23)]


def test_dias_multiplo_del_lote_no_deja_lote_vacio():
    assert dividir_en_lotes(30, 10) == [(0, 0, 10), (1, 10, 20), (2, 20, 30)]


def test_lote_mayor_que_los_dias_es_un_solo_lote():
    assert dividir_en_lotes(5, 100) == [(0, 0, 5)]


@pytest.mark.parametrize("dias,lote", [(0, 10), (10, 0), (-1, 5)])
def test_dividir_rechaza_valores_invalidos(dias, lote):
    with pytest.raises(ValueError):
        dividir_en_lotes(dias, lote)


@pytest.mark.parametrize("trabajadores", [1, 2, 4])
def test_23_dias_276_entregas_sin_duplicados_ni_faltantes(ruta_caso, trabajadores):
    config = cargar_caso(ruta_caso).con(dias=23, tamano_lote=10, trabajadores=trabajadores)
    acumulado = ejecutar_multiproceso(config)
    assert acumulado.jornadas == 23
    assert acumulado.entregas == 276
    assert acumulado.rangos == [(0, 23)]  # ids 0..22 exactamente una vez
    assert multiprocessing.active_children() == []


def test_mas_trabajadores_que_lotes_funciona(ruta_caso):
    config = cargar_caso(ruta_caso).con(dias=5, tamano_lote=100, trabajadores=4)
    acumulado = ejecutar_multiproceso(config)
    assert acumulado.jornadas == 5 and acumulado.rangos == [(0, 5)]


def test_mas_lotes_que_mensajes_admite_una_cola_en_macos(ruta_caso):
    """32 767 es el máximo de una Queue en macOS: enviar todo de una vez bloqueaba iniciar()."""
    config = cargar_caso(ruta_caso).con(dias=40_000, tamano_lote=1, trabajadores=2)
    assert ejecutar_multiproceso(config).rangos == [(0, 40_000)]


@pytest.mark.parametrize("en_cola", [1, 3])
def test_despacho_por_tandas(ruta_caso, monkeypatch, en_cola):
    monkeypatch.setattr(modulo, "LOTES_EN_COLA", en_cola)
    config = cargar_caso(ruta_caso).con(dias=230, tamano_lote=10, trabajadores=2)
    assert ejecutar_multiproceso(config).rangos == [(0, 230)]


def test_cancelar_despierta_a_quien_espera_una_tarea(ruta_caso, monkeypatch):
    """Con la cola vacía y lotes sin enviar, los trabajadores esperan en get(): cancelar debe liberarlos."""
    monkeypatch.setattr(modulo, "LOTES_EN_COLA", 1)
    c = CoordinadorMultiproceso(cargar_caso(ruta_caso).con(dias=1_000, tamano_lote=10, trabajadores=4))
    c.iniciar()
    time.sleep(1)  # terminan el único lote y se quedan esperando
    c.cancelar()
    inicio = time.monotonic()
    while c.sondear().estado == EJECUTANDO and time.monotonic() - inicio < 10:
        c.esperar()
    c.cerrar()
    assert c.estado == "cancelada" and time.monotonic() - inicio < 2
    assert c.codigos_salida == (0, 0, 0, 0)


def test_codigos_de_salida_se_verifican_al_cerrar(ruta_caso):
    config = cargar_caso(ruta_caso).con(dias=100, trabajadores=2)
    c = CoordinadorMultiproceso(config)
    c.iniciar()
    while c.sondear().estado == EJECUTANDO:
        c.esperar()
    c.cerrar()
    assert c.estado == COMPLETADA and c.codigos_salida == (0, 0)

    c = CoordinadorMultiproceso(config)
    c._objetivo = falsos.completa_y_sale_mal
    c.iniciar()
    while c.sondear().estado == EJECUTANDO:
        c.esperar()
    c.cerrar()
    assert c.estado == "error" and "códigos de salida" in c.mensaje_error


def test_el_progreso_sigue_al_calculo(ruta_caso):
    """Sin ceder el GIL en el trabajador, los resultados quedaban retenidos y llegaban de golpe al final."""
    config = cargar_caso(ruta_caso).con(dias=400_000, tamano_lote=100, trabajadores=2)
    c = CoordinadorMultiproceso(config)
    inicio = time.perf_counter()
    c.iniciar()
    al_80 = None
    while c.sondear().estado == EJECUTANDO:
        if al_80 is None and c.acumulador.jornadas >= 0.8 * config.dias:
            al_80 = time.perf_counter() - inicio
        time.sleep(0.02)  # como la GUI: un sondeo cada 20 ms
    total = time.perf_counter() - inicio
    c.cerrar()
    assert c.estado == COMPLETADA
    assert al_80 is not None and al_80 < 0.93 * total, f"80 % consolidado a los {al_80:.2f} s de {total:.2f} s"

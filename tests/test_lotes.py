"""Validación 3 (Jordy): días no divisible por el lote."""
import multiprocessing

import pytest

from distribucion.configuracion import cargar_caso
from distribucion.multiproceso.coordinador import ejecutar_multiproceso
from distribucion.multiproceso.mensajes import dividir_en_lotes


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

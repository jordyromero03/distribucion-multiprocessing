"""Validación 3: días no divisible por el lote."""
import pytest

pytestmark = pytest.mark.skip(reason="pendiente: Bloques 1 y 2")


def test_23_dias_lote_10_da_tres_lotes_con_el_ultimo_de_3():
    """dividir_en_lotes(23, 10) == [(0,0,10),(1,10,20),(2,20,23)]."""


def test_23_dias_276_entregas_sin_duplicados_ni_faltantes():
    """Multiproceso con 23 días y lote 10: 23 jornadas, 276 entregas, ids 0..22 exactamente una vez."""

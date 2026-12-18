"""Validación 2: misma semilla y configuración → secuencial = multiproceso con 1 y 2 trabajadores."""
import pytest

pytestmark = pytest.mark.skip(reason="pendiente: Bloques 1 y 2")


def test_mismo_dia_mismo_resultado_sin_importar_el_proceso():
    """simular(id) repetido y desde otro SimuladorJornada da lo mismo."""


def test_conteos_y_acumuladores_enteros_identicos():
    """secuencial vs multiproceso(1) vs multiproceso(2): campos enteros exactamente iguales."""


def test_promedios_equivalentes_con_tolerancia_explicita():
    """Indicadores iguales con tolerancia 1e-9."""

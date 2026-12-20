"""Validación 2: misma semilla y configuración → secuencial = multiproceso con 1 y 2 trabajadores.

Parte secuencial (Michael): reproducibilidad por día, independencia del orden y de los bloques.
Parte multiproceso (Jordy): se activa sola cuando ejecutar_multiproceso deja de lanzar NotImplementedError.
"""
import pytest

from distribucion.configuracion import cargar_caso
from distribucion.resultados import Acumulador, Indicadores
from distribucion.secuencial import EjecutorSecuencial, ejecutar_secuencial
from distribucion.simulador import SimuladorJornada

TOLERANCIA = 1e-9
CAMPOS_ENTEROS = ("jornadas", "entregas", "puntuales", "jornadas_puntuales", "retraso_total_min",
                  "costo_total_usd", "puntuales_por_vehiculo", "entregas_por_vehiculo", "rangos")


@pytest.fixture(scope="module")
def config(ruta_caso):
    return cargar_caso(ruta_caso).con(dias=1_000, tamano_lote=100, semilla_base=2026)


@pytest.fixture(scope="module")
def referencia(config):
    return ejecutar_secuencial(config)


def multiproceso(config, trabajadores):
    from distribucion.multiproceso.coordinador import ejecutar_multiproceso
    try:
        return ejecutar_multiproceso(config.con(trabajadores=trabajadores))
    except NotImplementedError:
        pytest.skip("pendiente: Bloque 2 (multiproceso)")


def test_mismo_dia_mismo_resultado_sin_importar_el_proceso(config):
    """simular(id) repetido y desde otro SimuladorJornada da lo mismo."""
    a, b = SimuladorJornada(config), SimuladorJornada(config.con())
    for dia in (0, 1, 499, 999):
        assert a.simular(dia) == a.simular(dia) == b.simular(dia)


def test_el_orden_de_los_dias_no_cambia_el_acumulado(config, referencia):
    """Simular de atrás hacia adelante (otro orden, como llegarían los lotes) da el mismo acumulador."""
    simulador, al_reves = SimuladorJornada(config), Acumulador()
    for dia in reversed(range(config.dias)):
        al_reves.agregar(simulador.simular(dia))
    assert al_reves.a_dict() == referencia.a_dict()


def test_sumar_acumuladores_por_lote_equivale_al_total(config, referencia):
    """Sumar acumuladores parciales (lo que hace el coordinador) = acumular día a día."""
    simulador, total = SimuladorJornada(config), Acumulador()
    for inicio in range(0, config.dias, 300):  # lotes desordenados
        parcial = Acumulador()
        for dia in range(inicio, min(inicio + 300, config.dias)):
            parcial.agregar(simulador.simular(dia))
        total.sumar(Acumulador.desde_dict(parcial.a_dict()))  # pasando por dict, como por la cola
    assert total.a_dict() == referencia.a_dict()
    assert total.rangos == [(0, config.dias)]


def test_el_tamano_de_bloque_del_secuencial_no_cambia_nada(config, referencia):
    ejecutor = EjecutorSecuencial(config)
    while not ejecutor.avanzar(7):
        pass
    assert ejecutor.dias_completados == config.dias
    assert ejecutor.acumulador.a_dict() == referencia.a_dict()


@pytest.mark.parametrize("trabajadores", [1, 2])
def test_conteos_y_acumuladores_enteros_identicos(config, referencia, trabajadores):
    """secuencial vs multiproceso(1) vs multiproceso(2): campos enteros exactamente iguales."""
    paralelo = multiproceso(config, trabajadores)
    for campo in CAMPOS_ENTEROS:
        assert getattr(paralelo, campo) == getattr(referencia, campo), campo


@pytest.mark.parametrize("trabajadores", [1, 2])
def test_promedios_equivalentes_con_tolerancia_explicita(config, referencia, trabajadores):
    """Indicadores iguales con tolerancia 1e-9."""
    a = Indicadores.desde(referencia, config)
    b = Indicadores.desde(multiproceso(config, trabajadores), config)
    for campo in ("entregas_puntuales_pct", "jornadas_puntuales_pct",
                  "retraso_promedio_entrega_min", "costo_promedio_diario_usd"):
        assert abs(getattr(a, campo) - getattr(b, campo)) <= TOLERANCIA, campo
    for vehiculo, valor in a.puntuales_por_vehiculo_pct.items():
        assert abs(valor - b.puntuales_por_vehiculo_pct[vehiculo]) <= TOLERANCIA
    assert a.meta_cumplida == b.meta_cumplida

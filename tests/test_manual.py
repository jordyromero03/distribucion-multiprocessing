"""Validación 1 (Bloque 1, Michael): ruta mínima a mano con una entrega a las 12:00 y otra posterior.

Cómo se controlan los valores: viaje_min = viaje_max y descarga_min = descarga_max (el azar no
puede elegir otro valor) y p = 0 (nunca hay incidente). Así el reloj se calcula a mano:
08:00 (480) + viaje + descarga.
"""
import pytest

from distribucion.configuracion import ConfiguracionCaso, cargar_caso
from distribucion.modelo import Parada, Ruta
from distribucion.resultados import Acumulador, Indicadores
from distribucion.simulador import SimuladorJornada

DESCARGA = 10


def ruta_fija(vehiculo: str, viajes: list[int], primer_cliente: int) -> Ruta:
    paradas, origen = [], "DEP"
    for i, viaje in enumerate(viajes):
        cliente = f"R{primer_cliente + i:02d}"
        paradas.append(Parada(cliente, origen, viaje, viaje))
        origen = cliente
    return Ruta(vehiculo, tuple(paradas))


@pytest.fixture
def base(ruta_caso) -> ConfiguracionCaso:
    return cargar_caso(ruta_caso).con(
        probabilidad_incidente=0.0, descarga_min_minutos=DESCARGA, descarga_max_minutos=DESCARGA)


def test_entrega_exactamente_a_las_12_es_puntual(base):
    """1 parada, viaje fijo y descarga fija, p = 0: 08:00 + viaje + descarga = 720 → puntual, retraso 0."""
    config = base.con(rutas=(ruta_fija("V1", [230], 1), ruta_fija("V2", [230], 7)))
    r = SimuladorJornada(config).simular(0)
    assert 480 + 230 + DESCARGA == 720
    assert r.puntuales_por_vehiculo == {"V1": 1, "V2": 1}
    assert r.tardias_por_vehiculo == {"V1": 0, "V2": 0}
    assert r.retraso_total_min == 0
    assert r.costo_usd == 2 * 60
    assert r.jornada_puntual


def test_entrega_un_minuto_despues_es_tardia_y_penaliza(base):
    """Mismo caso con 721: retraso 1, costo = 2 × 60 + 15."""
    config = base.con(rutas=(ruta_fija("V1", [230], 1), ruta_fija("V2", [231], 7)))
    r = SimuladorJornada(config).simular(0)
    assert r.puntuales_por_vehiculo == {"V1": 1, "V2": 0}
    assert r.tardias_por_vehiculo == {"V1": 0, "V2": 1}
    assert r.retraso_total_min == 1
    assert r.costo_usd == 2 * 60 + 15
    assert not r.jornada_puntual


def test_reloj_se_reinicia_a_las_8_en_cada_vehiculo(base):
    """V2 no hereda el reloj de V1."""
    # V1: 480+210 = 690 (puntual), 690+210 = 900 (tardía, retraso 180). V2: 480+40 = 520 (puntual)
    config = base.con(rutas=(ruta_fija("V1", [200, 200], 1), ruta_fija("V2", [30], 7)))
    r = SimuladorJornada(config).simular(0)
    assert r.puntuales_por_vehiculo == {"V1": 1, "V2": 1}
    assert r.tardias_por_vehiculo == {"V1": 1, "V2": 0}
    assert r.retraso_total_min == 180
    assert r.costo_usd == 2 * 60 + 15


def test_la_tardia_sigue_la_ruta_y_acumula_retrasos(base):
    """Pasado el límite el vehículo no se detiene: cada entrega siguiente también suma su retraso."""
    # 480+240 = 720 (puntual), 720+20 = 740 (retraso 20), 740+20 = 760 (retraso 40)
    config = base.con(rutas=(ruta_fija("V1", [230, 10, 10], 1), ruta_fija("V2", [30], 7)))
    r = SimuladorJornada(config).simular(0)
    assert r.tardias_por_vehiculo["V1"] == 2
    assert r.retraso_total_min == 60
    assert r.costo_usd == 2 * 60 + 2 * 15


def test_indicadores_del_caso_a_mano(base):
    config = base.con(dias=1, rutas=(ruta_fija("V1", [230], 1), ruta_fija("V2", [231], 7)))
    acumulador = Acumulador()
    acumulador.agregar(SimuladorJornada(config).simular(0))
    ind = Indicadores.desde(acumulador, config)
    assert ind.entregas_puntuales_pct == 50.0
    assert ind.jornadas_puntuales_pct == 0.0
    assert ind.retraso_promedio_entrega_min == 0.5
    assert ind.costo_promedio_diario_usd == 135.0
    assert ind.puntuales_por_vehiculo_pct == {"V1": 100.0, "V2": 0.0}
    assert ind.meta_cumplida is False


def test_sin_dias_completados_da_sin_datos(base):
    ind = Indicadores.desde(Acumulador(), base)
    assert ind.entregas_puntuales_pct is None and ind.meta_cumplida is None
    assert ind.puntuales_por_vehiculo_pct == {"V1": None, "V2": None}

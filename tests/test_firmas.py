"""Congela la interfaz entre bloques: si alguien cambia una firma sin avisar, esta prueba falla."""
import inspect

import pytest

from distribucion.configuracion import ConfiguracionCaso, ErrorConfiguracion, cargar_caso
from distribucion.experimentos import ejecutar_experimentos, escribir_equipo
from distribucion.gui.app import AplicacionDistribucion
from distribucion.multiproceso.coordinador import (
    CoordinadorMultiproceso, EstadoEjecucion, ejecutar_multiproceso)
from distribucion.multiproceso.mensajes import dividir_en_lotes
from distribucion.multiproceso.trabajador import trabajar
from distribucion.resultados import Acumulador, Indicadores, ResultadoJornada
from distribucion.secuencial import EjecutorSecuencial, ejecutar_secuencial
from distribucion.simulador import SimuladorJornada

FIRMAS = [
    (cargar_caso, ["ruta"]),
    (ConfiguracionCaso.con, ["self"]),
    (ConfiguracionCaso.desde_dict, ["datos"]),
    (SimuladorJornada.__init__, ["self", "config"]),
    (SimuladorJornada.simular, ["self", "id_dia"]),
    (Acumulador.agregar, ["self", "resultado"]),
    (Acumulador.sumar, ["self", "otro"]),
    (Acumulador.desde_dict, ["datos"]),
    (Indicadores.desde, ["acumulador", "config"]),
    (EjecutorSecuencial.avanzar, ["self", "max_dias"]),
    (ejecutar_secuencial, ["config", "cancelar"]),
    (dividir_en_lotes, ["dias", "tamano_lote"]),
    (trabajar, ["config_dict", "cola_tareas", "cola_resultados", "evento_cancelar"]),
    (CoordinadorMultiproceso.__init__, ["self", "config"]),
    (CoordinadorMultiproceso.sondear, ["self"]),
    (CoordinadorMultiproceso.cancelar, ["self"]),
    (CoordinadorMultiproceso.cerrar, ["self"]),
    (ejecutar_multiproceso, ["config", "cancelar"]),
    (ejecutar_experimentos, ["ruta_json", "salida_csv"]),
    (escribir_equipo, ["salida_txt"]),
    (AplicacionDistribucion.__init__, ["self", "ruta_json"]),
    (AplicacionDistribucion.ejecutar, ["self"]),
]


@pytest.mark.parametrize("funcion,parametros", FIRMAS, ids=lambda x: getattr(x, "__qualname__", ""))
def test_firma_congelada(funcion, parametros):
    esperados = list(inspect.signature(funcion).parameters)
    if funcion is ConfiguracionCaso.con:
        assert esperados == ["self", "cambios"]
    else:
        assert esperados == parametros


def test_estado_ejecucion_tiene_los_campos_acordados():
    campos = set(EstadoEjecucion.__dataclass_fields__)
    assert {"estado", "dias_completados", "dias_totales", "lotes_recibidos",
            "lotes_totales", "pids", "mensaje_error"} <= campos


def test_resultado_jornada_tiene_los_campos_acordados():
    assert {"id_dia", "puntuales_por_vehiculo", "tardias_por_vehiculo", "retraso_total_min",
            "costo_usd", "jornada_puntual"} <= set(ResultadoJornada.__dataclass_fields__)


def test_error_configuracion_es_excepcion():
    assert issubclass(ErrorConfiguracion, Exception)

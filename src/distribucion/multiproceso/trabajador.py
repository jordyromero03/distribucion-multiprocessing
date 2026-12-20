import os
import sys
import traceback

from distribucion.configuracion import ConfiguracionCaso
from distribucion.multiproceso.mensajes import ERROR, FIN, RESULTADO
from distribucion.resultados import Acumulador
from distribucion.simulador import SimuladorJornada

INTERVALO_GIL_S = 0.0002


def trabajar(config_dict: dict, cola_tareas, cola_resultados, evento_cancelar) -> None:
    """Función de nivel módulo para multiprocessing.Process (spawn). Solo recibe datos serializables."""
    # El hilo interno de la Queue necesita el GIL para enviar cada resultado; con el intervalo por omisión (5 ms)
    # el cálculo lo acapara, los resultados salen a unos 200 por segundo y el progreso de la GUI se atrasa.
    sys.setswitchinterval(INTERVALO_GIL_S)
    pid = os.getpid()
    lote_actual = None
    try:
        simulador = SimuladorJornada(ConfiguracionCaso.desde_dict(config_dict))
        while True:
            tarea = cola_tareas.get()
            if tarea is None:  # centinela: ya no hay más lotes
                break
            _, lote_actual, dia_inicio, dia_fin = tarea
            acumulador = Acumulador.vacio()
            hechos = 0
            for id_dia in range(dia_inicio, dia_fin):
                if evento_cancelar.is_set():  # se consulta entre jornadas: nunca a media jornada
                    break
                acumulador.agregar(simulador.simular(id_dia))
                hechos += 1
            if hechos:
                cola_resultados.put((RESULTADO, lote_actual, pid, dia_inicio, hechos, acumulador.a_dict()))
            if hechos < dia_fin - dia_inicio:  # cancelado a mitad del lote: no toma más
                break
        cola_resultados.put((FIN, pid))
    except Exception:
        cola_resultados.put((ERROR, pid, lote_actual, traceback.format_exc()))
        raise SystemExit(1) from None

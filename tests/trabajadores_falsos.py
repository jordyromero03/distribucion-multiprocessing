"""Trabajadores que fallan a propósito; a nivel de módulo para que `spawn` los pueda importar."""
import os

from distribucion.multiproceso.mensajes import FIN
from distribucion.multiproceso.trabajador import trabajar


def lanza_excepcion(config_dict, cola_tareas, cola_resultados, evento_cancelar):
    cola_tareas.get()
    raise RuntimeError("fallo provocado por la prueba")


def muere_sin_avisar(config_dict, cola_tareas, cola_resultados, evento_cancelar):
    os._exit(3)


def termina_sin_hacer_nada(config_dict, cola_tareas, cola_resultados, evento_cancelar):
    cola_resultados.put((FIN, os.getpid()))


def completa_y_sale_mal(config_dict, cola_tareas, cola_resultados, evento_cancelar):
    trabajar(config_dict, cola_tareas, cola_resultados, evento_cancelar)
    raise SystemExit(4)

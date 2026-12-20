"""Topes del multiproceso que se revisan antes de crear procesos (GUI y terminal)."""
from multiprocessing.synchronize import SEM_VALUE_MAX

from distribucion.configuracion import ConfiguracionCaso, ErrorConfiguracion
from distribucion.presentacion import numero

MAX_TRABAJADORES = 64  # que un cero de más no deje el equipo sin responder
# Los lotes se encolan antes de arrancar los procesos, y una Queue admite SEM_VALUE_MAX mensajes
# (32 767 en macOS): con más, put() se bloquearía para siempre.
MAX_LOTES = min(200_000, SEM_VALUE_MAX - MAX_TRABAJADORES)


def validar_reparto(config: ConfiguracionCaso) -> ConfiguracionCaso:
    if config.trabajadores > MAX_TRABAJADORES:
        raise ErrorConfiguracion(f"Usar como máximo {MAX_TRABAJADORES} trabajadores.")
    if config.dias > MAX_LOTES * config.tamano_lote:
        raise ErrorConfiguracion(f"Son más de {numero(MAX_LOTES)} lotes; aumentar los días por lote.")
    return config

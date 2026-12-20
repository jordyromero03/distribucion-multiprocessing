"""Topes del multiproceso que se revisan antes de crear procesos (GUI y terminal)."""
from distribucion.configuracion import ConfiguracionCaso, ErrorConfiguracion
from distribucion.presentacion import numero

MAX_TRABAJADORES = 64  # que un cero de más no deje el equipo sin responder
MAX_LOTES = 200_000  # con más, casi todo el tiempo se iría en mensajes


def validar_reparto(config: ConfiguracionCaso) -> ConfiguracionCaso:
    if config.trabajadores > MAX_TRABAJADORES:
        raise ErrorConfiguracion(f"Usar como máximo {MAX_TRABAJADORES} trabajadores.")
    if config.dias > MAX_LOTES * config.tamano_lote:
        raise ErrorConfiguracion(f"Son más de {numero(MAX_LOTES)} lotes; aumentar los días por lote.")
    return config

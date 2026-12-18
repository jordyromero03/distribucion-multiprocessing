from threading import Event
from typing import Optional

from distribucion.configuracion import ConfiguracionCaso
from distribucion.resultados import Acumulador


class EjecutorSecuencial:
    def __init__(self, config: ConfiguracionCaso) -> None:
        self.config = config
        self.acumulador = Acumulador()
        self.dias_completados = 0

    def avanzar(self, max_dias: int) -> bool:
        """Simula el siguiente bloque corto de jornadas; True cuando ya terminó todos los días."""
        raise NotImplementedError("Bloque 1 (Michael)")


def ejecutar_secuencial(config: ConfiguracionCaso, cancelar: Optional[Event] = None) -> Acumulador:
    raise NotImplementedError("Bloque 1 (Michael)")

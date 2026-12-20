from threading import Event
from typing import Optional

from distribucion.configuracion import ConfiguracionCaso
from distribucion.resultados import Acumulador
from distribucion.simulador import SimuladorJornada

BLOQUE_POR_DEFECTO = 1_000


class EjecutorSecuencial:
    def __init__(self, config: ConfiguracionCaso) -> None:
        self.config = config
        self.acumulador = Acumulador()
        self.dias_completados = 0
        self._simulador = SimuladorJornada(config)

    @property
    def terminado(self) -> bool:
        return self.dias_completados >= self.config.dias

    def avanzar(self, max_dias: int) -> bool:
        """Simula el siguiente bloque corto de jornadas; True cuando ya terminó todos los días."""
        fin = min(self.dias_completados + max(1, max_dias), self.config.dias)
        for id_dia in range(self.dias_completados, fin):
            self.acumulador.agregar(self._simulador.simular(id_dia))
        self.dias_completados = fin
        return self.terminado


def ejecutar_secuencial(config: ConfiguracionCaso, cancelar: Optional[Event] = None) -> Acumulador:
    """Sin GUI: avanza por bloques y revisa la cancelación entre bloques (solo jornadas completas)."""
    ejecutor = EjecutorSecuencial(config)
    while not ejecutor.avanzar(BLOQUE_POR_DEFECTO):
        if cancelar is not None and cancelar.is_set():
            break
    return ejecutor.acumulador

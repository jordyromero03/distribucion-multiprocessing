from dataclasses import dataclass
from threading import Event
from typing import Optional

from distribucion.configuracion import ConfiguracionCaso
from distribucion.resultados import Acumulador

EJECUTANDO = "ejecutando"
COMPLETADA = "completada"
CANCELADA = "cancelada"
ERROR = "error"


@dataclass(frozen=True)
class EstadoEjecucion:
    estado: str
    dias_completados: int
    dias_totales: int
    lotes_recibidos: int
    lotes_totales: int
    pids: tuple[int, ...]
    mensaje_error: Optional[str] = None


class CoordinadorMultiproceso:
    def __init__(self, config: ConfiguracionCaso) -> None:
        self.config = config
        self.acumulador = Acumulador()

    def iniciar(self) -> None:
        """Crea contexto spawn, colas, evento y procesos; encola los lotes y un centinela por trabajador."""
        raise NotImplementedError("Bloque 2 (Jordy)")

    def sondear(self) -> EstadoEjecucion:
        """No bloquea (get_nowait): consolida resultados, detecta errores y procesos caídos."""
        raise NotImplementedError("Bloque 2 (Jordy)")

    def cancelar(self) -> None:
        raise NotImplementedError("Bloque 2 (Jordy)")

    def cerrar(self) -> None:
        """Vacía la cola, join con tiempo y terminate() solo como último recurso."""
        raise NotImplementedError("Bloque 2 (Jordy)")


def ejecutar_multiproceso(config: ConfiguracionCaso, cancelar: Optional[Event] = None) -> Acumulador:
    raise NotImplementedError("Bloque 2 (Jordy)")

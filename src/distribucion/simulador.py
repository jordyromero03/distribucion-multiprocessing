from distribucion.configuracion import ConfiguracionCaso
from distribucion.resultados import ResultadoJornada


class SimuladorJornada:
    def __init__(self, config: ConfiguracionCaso) -> None:
        self.config = config

    def simular(self, id_dia: int) -> ResultadoJornada:
        """Una jornada completa con random.Random(semilla_base + id_dia); orden de sorteos fijo."""
        raise NotImplementedError("Bloque 1 (Michael)")

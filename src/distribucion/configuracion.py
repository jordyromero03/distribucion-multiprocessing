from dataclasses import dataclass, replace

from distribucion.modelo import Ruta


class ErrorConfiguracion(Exception):
    """El archivo del caso o un parámetro de la GUI no es válido; el mensaje se muestra tal cual."""


@dataclass(frozen=True)
class ConfiguracionCaso:
    hora_salida_min: int
    hora_limite_min: int
    descarga_min_minutos: int
    descarga_max_minutos: int
    probabilidad_incidente: float
    demora_incidente_minutos: int
    costo_vehiculo_usd: int
    penalizacion_entrega_tardia_usd: int
    meta_jornadas_puntuales: float
    dias: int
    semilla_base: int
    trabajadores: int
    tamano_lote: int
    rutas: tuple[Ruta, ...]

    def con(self, **cambios) -> "ConfiguracionCaso":
        """Copia nueva con los cambios aplicados y revalidada; la original no se toca."""
        return replace(self, **cambios).validar()

    def validar(self) -> "ConfiguracionCaso":
        raise NotImplementedError("Bloque 1 (Michael)")

    def a_dict(self) -> dict:
        raise NotImplementedError("Bloque 1 (Michael)")

    @staticmethod
    def desde_dict(datos: dict) -> "ConfiguracionCaso":
        raise NotImplementedError("Bloque 1 (Michael)")


def cargar_caso(ruta: str) -> ConfiguracionCaso:
    raise NotImplementedError("Bloque 1 (Michael)")

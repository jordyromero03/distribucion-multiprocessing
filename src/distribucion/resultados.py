from dataclasses import dataclass, field
from typing import Optional

from distribucion.configuracion import ConfiguracionCaso


@dataclass(frozen=True)
class ResultadoJornada:
    id_dia: int
    puntuales_por_vehiculo: dict[str, int]
    tardias_por_vehiculo: dict[str, int]
    retraso_total_min: int
    costo_usd: int
    jornada_puntual: bool


@dataclass
class Acumulador:
    jornadas: int = 0
    entregas: int = 0
    puntuales: int = 0
    jornadas_puntuales: int = 0
    retraso_total_min: int = 0
    costo_total_usd: int = 0
    puntuales_por_vehiculo: dict[str, int] = field(default_factory=dict)
    entregas_por_vehiculo: dict[str, int] = field(default_factory=dict)
    rangos: list[tuple[int, int]] = field(default_factory=list)

    @staticmethod
    def vacio() -> "Acumulador":
        raise NotImplementedError("Bloque 1 (Michael)")

    def agregar(self, resultado: ResultadoJornada) -> None:
        raise NotImplementedError("Bloque 1 (Michael)")

    def sumar(self, otro: "Acumulador") -> None:
        raise NotImplementedError("Bloque 1 (Michael)")

    def a_dict(self) -> dict:
        raise NotImplementedError("Bloque 1 (Michael)")

    @staticmethod
    def desde_dict(datos: dict) -> "Acumulador":
        raise NotImplementedError("Bloque 1 (Michael)")


@dataclass(frozen=True)
class Indicadores:
    """None significa «sin datos» (no se completó ningún día)."""
    entregas_puntuales_pct: Optional[float]
    jornadas_puntuales_pct: Optional[float]
    retraso_promedio_entrega_min: Optional[float]
    costo_promedio_diario_usd: Optional[float]
    puntuales_por_vehiculo_pct: dict[str, Optional[float]]
    meta_cumplida: Optional[bool]

    @staticmethod
    def desde(acumulador: Acumulador, config: ConfiguracionCaso) -> "Indicadores":
        raise NotImplementedError("Bloque 1 (Michael)")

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


def _unir_rangos(rangos: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Ordena y junta rangos [ini, fin) contiguos; los solapes NO se esconden (los detecta el coordinador)."""
    unidos: list[tuple[int, int]] = []
    for inicio, fin in sorted(rangos):
        if unidos and unidos[-1][1] == inicio:
            unidos[-1] = (unidos[-1][0], fin)
        else:
            unidos.append((inicio, fin))
    return unidos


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
        return Acumulador()

    def agregar(self, resultado: ResultadoJornada) -> None:
        self.jornadas += 1
        for vehiculo, puntuales in resultado.puntuales_por_vehiculo.items():
            entregas = puntuales + resultado.tardias_por_vehiculo.get(vehiculo, 0)
            self.puntuales += puntuales
            self.entregas += entregas
            self.puntuales_por_vehiculo[vehiculo] = self.puntuales_por_vehiculo.get(vehiculo, 0) + puntuales
            self.entregas_por_vehiculo[vehiculo] = self.entregas_por_vehiculo.get(vehiculo, 0) + entregas
        self.jornadas_puntuales += int(resultado.jornada_puntual)
        self.retraso_total_min += resultado.retraso_total_min
        self.costo_total_usd += resultado.costo_usd
        dia = resultado.id_dia
        if self.rangos and self.rangos[-1][1] == dia:
            self.rangos[-1] = (self.rangos[-1][0], dia + 1)
        else:
            self.rangos = _unir_rangos(self.rangos + [(dia, dia + 1)])

    def sumar(self, otro: "Acumulador") -> None:
        """Suma de enteros: el resultado no depende del orden en que lleguen los lotes."""
        self.jornadas += otro.jornadas
        self.entregas += otro.entregas
        self.puntuales += otro.puntuales
        self.jornadas_puntuales += otro.jornadas_puntuales
        self.retraso_total_min += otro.retraso_total_min
        self.costo_total_usd += otro.costo_total_usd
        for vehiculo, valor in otro.puntuales_por_vehiculo.items():
            self.puntuales_por_vehiculo[vehiculo] = self.puntuales_por_vehiculo.get(vehiculo, 0) + valor
        for vehiculo, valor in otro.entregas_por_vehiculo.items():
            self.entregas_por_vehiculo[vehiculo] = self.entregas_por_vehiculo.get(vehiculo, 0) + valor
        self.rangos = _unir_rangos(self.rangos + list(otro.rangos))

    def tardias_por_vehiculo(self) -> dict[str, int]:
        return {v: self.entregas_por_vehiculo[v] - self.puntuales_por_vehiculo.get(v, 0)
                for v in self.entregas_por_vehiculo}

    def a_dict(self) -> dict:
        return {
            "jornadas": self.jornadas,
            "entregas": self.entregas,
            "puntuales": self.puntuales,
            "jornadas_puntuales": self.jornadas_puntuales,
            "retraso_total_min": self.retraso_total_min,
            "costo_total_usd": self.costo_total_usd,
            "puntuales_por_vehiculo": dict(self.puntuales_por_vehiculo),
            "entregas_por_vehiculo": dict(self.entregas_por_vehiculo),
            "rangos": [list(r) for r in self.rangos],
        }

    @staticmethod
    def desde_dict(datos: dict) -> "Acumulador":
        return Acumulador(
            jornadas=datos["jornadas"],
            entregas=datos["entregas"],
            puntuales=datos["puntuales"],
            jornadas_puntuales=datos["jornadas_puntuales"],
            retraso_total_min=datos["retraso_total_min"],
            costo_total_usd=datos["costo_total_usd"],
            puntuales_por_vehiculo=dict(datos["puntuales_por_vehiculo"]),
            entregas_por_vehiculo=dict(datos["entregas_por_vehiculo"]),
            rangos=[tuple(r) for r in datos["rangos"]],
        )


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
        dias = acumulador.jornadas
        if dias == 0 or acumulador.entregas == 0:
            return Indicadores(None, None, None, None,
                               {ruta.vehiculo_id: None for ruta in config.rutas}, None)
        jornadas_pct = 100 * acumulador.jornadas_puntuales / dias
        por_vehiculo = {
            v: (100 * acumulador.puntuales_por_vehiculo.get(v, 0) / entregas if entregas else None)
            for v, entregas in acumulador.entregas_por_vehiculo.items()
        }
        # la meta solo se evalúa con la corrida completa; una cancelada no sirve para concluir
        completa = dias == config.dias
        return Indicadores(
            entregas_puntuales_pct=100 * acumulador.puntuales / acumulador.entregas,
            jornadas_puntuales_pct=jornadas_pct,
            retraso_promedio_entrega_min=acumulador.retraso_total_min / acumulador.entregas,
            costo_promedio_diario_usd=acumulador.costo_total_usd / dias,
            puntuales_por_vehiculo_pct=por_vehiculo,
            meta_cumplida=(jornadas_pct >= 100 * config.meta_jornadas_puntuales) if completa else None,
        )

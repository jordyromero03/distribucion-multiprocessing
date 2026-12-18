from dataclasses import dataclass


@dataclass(frozen=True)
class Parada:
    cliente_id: str
    origen_id: str
    viaje_min_minutos: int
    viaje_max_minutos: int


@dataclass(frozen=True)
class Ruta:
    vehiculo_id: str
    paradas: tuple[Parada, ...]

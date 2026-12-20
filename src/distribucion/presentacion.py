"""Textos de resultados compartidos por la GUI y la terminal; no conoce widgets ni procesos."""
from typing import Optional

from distribucion.configuracion import ConfiguracionCaso
from distribucion.resultados import Acumulador, Indicadores

SIN_DATOS = "sin datos"


def numero(valor: Optional[float], decimales: int = 0, unidad: str = "") -> str:
    """1234.5 -> «1 234,50»; None -> «sin datos»."""
    if valor is None:
        return SIN_DATOS
    texto = f"{valor:,.{decimales}f}".replace(",", " ").replace(".", ",")
    return f"{texto} {unidad}".rstrip()


def texto_meta(indicadores: Indicadores, config: ConfiguracionCaso) -> str:
    meta = numero(100 * config.meta_jornadas_puntuales, 0, "%")
    if indicadores.meta_cumplida is None:
        return f"no se evalúa (corrida incompleta; meta {meta})"
    return f"estimación: {'se cumple' if indicadores.meta_cumplida else 'no se cumple'} (meta {meta})"


def filas_indicadores(acumulador: Acumulador, config: ConfiguracionCaso) -> list[tuple[str, str]]:
    ind = Indicadores.desde(acumulador, config)
    filas = [
        ("Jornadas completadas", f"{numero(acumulador.jornadas)} de {numero(config.dias)}"),
        ("Entregas puntuales", numero(ind.entregas_puntuales_pct, 2, "%")),
        ("Jornadas completamente puntuales", numero(ind.jornadas_puntuales_pct, 2, "%")),
        ("Retraso promedio por entrega", numero(ind.retraso_promedio_entrega_min, 3, "min")),
        ("Costo promedio diario", numero(ind.costo_promedio_diario_usd, 2, "USD")),
    ]
    tardias = acumulador.tardias_por_vehiculo()
    for vehiculo, pct in ind.puntuales_por_vehiculo_pct.items():
        texto = SIN_DATOS if pct is None else f"{numero(pct, 2, '%')} puntuales, {numero(tardias[vehiculo])} tardías"
        filas.append((f"Ruta {vehiculo}", texto))
    filas.append(("Meta de jornadas puntuales", texto_meta(ind, config)))
    return filas

TAMANOS = (10_000, 100_000)
MODOS = (("secuencial", 0), ("multiproceso", 1), ("multiproceso", 2))
REPETICIONES = 3
SEMILLA = 2026
LOTE = 100
COLUMNAS_CSV = (
    "tamano", "modo", "trabajadores", "lote", "semilla", "probabilidad", "demora",
    "repeticion", "dias_completados", "segundos", "estado",
    "entregas_puntuales_pct", "jornadas_puntuales_pct", "retraso_promedio_min", "costo_promedio_usd",
    "commit",
)


def ejecutar_experimentos(ruta_json: str, salida_csv: str) -> None:
    """18 corridas, una configuración a la vez; mide con time.perf_counter()."""
    raise NotImplementedError("Bloque 1 (Michael)")


def escribir_equipo(salida_txt: str) -> None:
    raise NotImplementedError("Bloque 1 (Michael)")

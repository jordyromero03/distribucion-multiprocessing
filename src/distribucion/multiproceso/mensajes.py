LOTE = "LOTE"
RESULTADO = "RESULTADO"
ERROR = "ERROR"
FIN = "FIN"
# cola_tareas:     (LOTE, lote_id, dia_inicio, dia_fin) y un None por trabajador
# cola_resultados: (RESULTADO, lote_id, pid, dia_inicio, dias_hechos, acumulador_dict)
#                  (ERROR, pid, lote_id, texto)
#                  (FIN, pid)


def dividir_en_lotes(dias: int, tamano_lote: int) -> list[tuple[int, int, int]]:
    """[(lote_id, dia_inicio, dia_fin_exclusivo)]; el último lote puede ser más corto."""
    raise NotImplementedError("Bloque 2 (Jordy)")

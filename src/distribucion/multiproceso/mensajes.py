LOTE = "LOTE"
RESULTADO = "RESULTADO"
ERROR = "ERROR"
FIN = "FIN"
# cola_tareas:     (LOTE, lote_id, dia_inicio, dia_fin_exclusivo) y un None por trabajador al final o al cancelar
# cola_resultados: (RESULTADO, lote_id, pid, dia_inicio, dias_hechos, acumulador_dict)
#                  (ERROR, pid, lote_id, texto)
#                  (FIN, pid)


def dividir_en_lotes(dias: int, tamano_lote: int) -> list[tuple[int, int, int]]:
    """[(lote_id, dia_inicio, dia_fin_exclusivo)]; el último lote puede ser más corto."""
    if dias < 1 or tamano_lote < 1:
        raise ValueError("dias y tamano_lote deben ser al menos 1")
    return [(lote_id, inicio, min(inicio + tamano_lote, dias))
            for lote_id, inicio in enumerate(range(0, dias, tamano_lote))]

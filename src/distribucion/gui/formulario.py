"""Lógica de la ventana que no necesita widgets: leer el formulario y comparar corridas."""
import re
from dataclasses import dataclass, replace
from typing import Optional

from distribucion.configuracion import ConfiguracionCaso, ErrorConfiguracion
from distribucion.limites import validar_reparto
from distribucion.presentacion import numero
from distribucion.resultados import Acumulador

SECUENCIAL = "secuencial"
MULTIPROCESO = "multiproceso"

# clave de ConfiguracionCaso -> etiqueta; rutas, horarios y costos no se editan: viven en el JSON
CAMPOS = {
    "dias": "Días a simular",
    "semilla_base": "Semilla",
    "trabajadores": "Trabajadores",
    "tamano_lote": "Días por lote",
    "probabilidad_incidente": "Probabilidad de incidente",
    "demora_incidente_minutos": "Demora por incidente (min)",
}


def _entero(texto: str, etiqueta: str) -> int:
    if not re.fullmatch(r"[+-]?[0-9]{1,15}", texto):
        raise ErrorConfiguracion(f"«{etiqueta}» debe ser un número entero (llegó «{texto}»).")
    return int(texto)


def _real(texto: str, etiqueta: str) -> float:
    try:
        return float(texto.replace(",", "."))
    except ValueError:
        raise ErrorConfiguracion(f"«{etiqueta}» debe ser un número (llegó «{texto}»).") from None


def leer_parametros(textos: dict[str, str], base: ConfiguracionCaso, modo: str) -> ConfiguracionCaso:
    """Convierte lo escrito en una configuración válida o lanza ErrorConfiguracion con el motivo."""
    cambios = {}
    for clave, etiqueta in CAMPOS.items():
        if clave == "trabajadores" and modo == SECUENCIAL:
            continue  # no aplica
        texto = textos[clave].strip()
        cambios[clave] = (_real if clave == "probabilidad_incidente" else _entero)(texto, etiqueta)
    config = base.con(**cambios)
    return validar_reparto(config) if modo == MULTIPROCESO else config


@dataclass(frozen=True)
class Corrida:
    """Una ejecución completada, para la tabla de comparación."""
    modo: str
    config: ConfiguracionCaso
    acumulador: Acumulador
    segundos: float

    @property
    def procesos(self) -> int:
        return self.config.trabajadores if self.modo == MULTIPROCESO else 1


def son_equivalentes(a: Corrida, b: Corrida) -> bool:
    """Mismo problema: trabajadores y lote cambian el reparto, no los resultados."""
    return replace(a.config, trabajadores=1, tamano_lote=1) == replace(b.config, trabajadores=1, tamano_lote=1)


def comparar(secuencial: Optional[Corrida], multiproceso: Optional[Corrida]) -> str:
    if secuencial is None or multiproceso is None:
        return "Completa una corrida de cada modo para compararlas."
    if not son_equivalentes(secuencial, multiproceso):
        return "No comparables: las dos corridas usaron parámetros distintos."
    aceleracion = secuencial.segundos / multiproceso.segundos
    eficiencia = aceleracion / multiproceso.procesos
    iguales = secuencial.acumulador == multiproceso.acumulador
    return (f"Aceleración S = {numero(aceleracion, 2)}   Eficiencia E = {numero(eficiencia, 2)}   "
            f"Resultados {'idénticos' if iguales else 'DISTINTOS'}")

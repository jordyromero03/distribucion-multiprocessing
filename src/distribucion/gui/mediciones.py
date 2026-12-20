import csv
from pathlib import Path

from distribucion import experimentos
from distribucion.gui.app import BLOQUE_S, REFRESCO_S, SONDEO_MS, AplicacionDistribucion
from distribucion.gui.formulario import SECUENCIAL
from distribucion.multiproceso.coordinador import COMPLETADA

PAUSA_ENTRE_CORRIDAS_MS = 300
REVISION_MS = 50

MEDICION_CON_GUI = (
    "aplicación con GUI, `python -m distribucion experimentos --gui`. "
    f"El progreso se redibuja como máximo cada {1000 * REFRESCO_S:.0f} ms en todos los modos; "
    f"multiproceso consulta la cola cada {SONDEO_MS} ms y secuencial calcula en bloques de {1000 * BLOQUE_S:.0f} ms. "
    "El tiempo excluye leer el JSON, escribir el CSV y mostrar los resultados.")


class MedicionEnGui:
    """Hace las 18 corridas con los mismos campos y botones que usa una persona, una a la vez."""

    def __init__(self, ruta_json: str, salida_csv: str) -> None:
        self.app = AplicacionDistribucion(ruta_json)
        self.salida = Path(salida_csv)
        self.terminada = False
        self.motivo = "Se cerró la ventana."
        self._commit = experimentos._commit_actual()
        self._plan = [(tamano, modo, trabajadores, repeticion)
                      for tamano in experimentos.TAMANOS
                      for modo, trabajadores in experimentos.MODOS
                      for repeticion in range(1, experimentos.REPETICIONES + 1)]

    def ejecutar(self) -> None:
        self.salida.parent.mkdir(parents=True, exist_ok=True)
        with open(self.salida, "w", newline="", encoding="utf-8") as archivo:
            self._archivo = archivo
            self._escritor = csv.DictWriter(archivo, fieldnames=experimentos.COLUMNAS_CSV)
            self._escritor.writeheader()
            self.app.raiz.lift()
            self.app.raiz.after(PAUSA_ENTRE_CORRIDAS_MS, self._siguiente)
            self.app.ejecutar()
        if self.terminada:
            experimentos.escribir_equipo_con(str(self.salida.with_name("equipo.txt")), MEDICION_CON_GUI)

    def _siguiente(self) -> None:
        if not self._plan:
            self.terminada = True
            self.app.cerrar()
            return
        self._actual = self._plan.pop(0)
        tamano, modo, trabajadores, _ = self._actual
        valores = {"dias": tamano, "semilla_base": experimentos.SEMILLA, "tamano_lote": experimentos.LOTE,
                   "trabajadores": max(1, trabajadores)}  # probabilidad y demora quedan como en el JSON
        for clave, valor in valores.items():
            self.app.textos[clave].set(str(valor))
        self.app.ultimas.pop(modo, None)
        (self.app.boton_secuencial if modo == SECUENCIAL else self.app.boton_multiproceso).invoke()
        self._revisar()

    def _revisar(self) -> None:
        if self.app.ocupada:
            self.app.raiz.after(REVISION_MS, self._revisar)
            return
        tamano, modo, trabajadores, repeticion = self._actual
        if self.app.estado != COMPLETADA:
            self.motivo = f"La corrida de {tamano} días terminó «{self.app.estado}». {self.app.texto_error.get()}"
            self.app.cerrar()
            return
        corrida = self.app.ultimas[modo]
        self._escritor.writerow(experimentos.fila_csv(
            corrida.config, modo, trabajadores, repeticion, corrida.acumulador, corrida.segundos, self._commit))
        self._archivo.flush()
        print(f"{tamano:>7} {modo:<12} p={trabajadores} rep {repeticion}: {corrida.segundos:.4f} s", flush=True)
        self.app.raiz.after(PAUSA_ENTRE_CORRIDAS_MS, self._siguiente)

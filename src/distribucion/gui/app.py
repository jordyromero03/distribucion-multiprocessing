import multiprocessing
import signal
import sys
import time
import tkinter as tk
import traceback
from tkinter import ttk
from typing import Optional

from distribucion.arranque import arrancar
from distribucion.configuracion import ErrorConfiguracion, cargar_caso
from distribucion.gui.macos import evitar_app_nap
from distribucion.gui.formulario import (
    CAMPOS, MULTIPROCESO, SECUENCIAL, Corrida, comparar, leer_parametros)
from distribucion.multiproceso.coordinador import (
    CANCELADA, COMPLETADA, EJECUTANDO, ERROR, MENSAJES_POR_SONDEO, CoordinadorMultiproceso)
from distribucion.presentacion import filas_indicadores, numero
from distribucion.secuencial import EjecutorSecuencial

LISTO = "listo"
CANCELANDO = "cancelando"
CERRANDO = "cerrando procesos"

SONDEO_MS = 20  # con 100 ms la espera pesaría más que el costo de los procesos en corridas cortas
PAUSA_MS = 1  # devuelve el control a Tk entre bloques de trabajo
BLOQUE_DIAS = 100
BLOQUE_S = 0.03  # tiempo máximo de cálculo secuencial entre dos turnos de la ventana
REFRESCO_S = 0.05  # no redibujar el progreso más de 20 veces por segundo
ESPERA_FALLO_S = 1.0  # tras un fallo, lo que se espera a los demás trabajadores antes de terminate()
REVISION_MS = 200  # cada cuánto se mira si hubo Ctrl+C en la terminal
PIDS_VISIBLES = 8
ROJO = "#d93025"


class AplicacionDistribucion:
    """Ventana Tkinter: parámetros validados, tres botones, progreso por after(), indicadores y comparación."""

    def __init__(self, ruta_json: str) -> None:
        self.ruta_json = ruta_json
        self.estado = LISTO
        self.modo: Optional[str] = None
        self.config = None
        self.ultimas: dict[str, Corrida] = {}
        self._secuencial: Optional[EjecutorSecuencial] = None
        self._coordinador: Optional[CoordinadorMultiproceso] = None
        self._cancelar_pedido = False
        self._lotes = 0  # recibidos hasta el sondeo anterior
        self._inicio = self._ultimo_refresco = 0.0
        self._pendiente: Optional[str] = None  # id del after() en espera
        self._ctrl_c = self._cerrada = False

        self.raiz = tk.Tk()
        evitar_app_nap()
        self.raiz.title("Distribución urbana: secuencial y multiproceso")
        self.raiz.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.raiz.report_callback_exception = self._error_inesperado
        self._construir()
        try:
            self.base = cargar_caso(ruta_json)
        except ErrorConfiguracion as error:
            self.base = None
            self._mostrar_error(str(error))
        else:
            for clave, texto in self.textos.items():
                texto.set(str(getattr(self.base, clave)))
        self._actualizar_controles()

    def ejecutar(self) -> None:
        anterior = signal.signal(signal.SIGINT, self._anotar_ctrl_c)
        self._revisar_ctrl_c()
        try:
            self.raiz.mainloop()
        finally:
            signal.signal(signal.SIGINT, anterior)
            self._liberar_procesos()

    def _anotar_ctrl_c(self, *_) -> None:
        self._ctrl_c = True  # se atiende en _revisar_ctrl_c, nunca a mitad de otra operación

    def _revisar_ctrl_c(self) -> None:
        """Python no atiende señales mientras Tk espera; este turno periódico le da la oportunidad."""
        if self._ctrl_c:
            self.cerrar()
        else:
            self.raiz.after(REVISION_MS, self._revisar_ctrl_c)

    # --- acciones de los botones ---

    def iniciar_secuencial(self) -> None:
        self._iniciar(SECUENCIAL)

    def iniciar_multiproceso(self) -> None:
        self._iniciar(MULTIPROCESO)

    def cancelar(self) -> None:
        if self.estado != EJECUTANDO:
            return
        self._cancelar_pedido = True
        if self._coordinador is not None:
            self._coordinador.cancelar()
        self._cambiar_estado(CANCELANDO)

    def cerrar(self) -> None:
        """Cierre de la ventana: primero se liberan procesos y colas, después se destruye."""
        if self._cerrada:
            return
        self._cerrada = True
        self._olvidar_pendiente()
        try:
            self._liberar_procesos()
        finally:
            self.raiz.update_idletasks()  # en macOS, destruir una ventana sin procesar puede hacer caer a Tk
            self.raiz.destroy()

    # --- ejecución ---

    @property
    def ocupada(self) -> bool:
        return self.estado in (EJECUTANDO, CANCELANDO, CERRANDO)

    def _iniciar(self, modo: str) -> None:
        if self.ocupada or self.base is None:
            return
        self._mostrar_error("")
        try:
            config = leer_parametros({c: t.get() for c, t in self.textos.items()}, self.base, modo)
        except ErrorConfiguracion as error:
            self._mostrar_error(str(error))
            return
        self.modo, self.config, self._cancelar_pedido = modo, config, False
        self._ultimo_refresco = 0.0
        self._limpiar_resultados()
        self._cambiar_estado(EJECUTANDO)
        self._pintar_progreso(0)
        self.raiz.update_idletasks()  # mostrar el bloqueo de controles antes de crear procesos
        self._inicio = time.perf_counter()
        if modo == SECUENCIAL:
            self._secuencial = EjecutorSecuencial(config)
            self._programar(PAUSA_MS, self._paso_secuencial)
            return
        self._coordinador = CoordinadorMultiproceso(config)
        try:
            arrancar(self._coordinador)
        except OSError as error:
            self._terminar(ERROR, f"No se pudieron crear los procesos: {error}")
            return
        pids = self._coordinador.pids
        resto = f" y {len(pids) - PIDS_VISIBLES} más" if len(pids) > PIDS_VISIBLES else ""
        self.texto_pids.set(", ".join(map(str, pids[:PIDS_VISIBLES])) + resto)
        self._programar(SONDEO_MS, self._paso_multiproceso)

    def _olvidar_pendiente(self) -> None:
        if self._pendiente is not None:
            self.raiz.after_cancel(self._pendiente)
            self._pendiente = None

    def _programar(self, espera_ms: int, paso) -> None:
        self._pendiente = self.raiz.after(espera_ms, paso)

    def _paso_secuencial(self) -> None:
        self._pendiente = None
        if self._cancelar_pedido:
            self._terminar(CANCELADA)
            return
        limite = time.perf_counter() + BLOQUE_S
        while not self._secuencial.avanzar(BLOQUE_DIAS):
            if time.perf_counter() >= limite:
                self._refrescar(self._secuencial.dias_completados)
                self._programar(PAUSA_MS, self._paso_secuencial)
                return
        self._terminar(COMPLETADA)

    def _paso_multiproceso(self) -> None:
        self._pendiente = None
        lotes_antes, foto = self._lotes, self._coordinador.sondear()
        self._lotes = foto.lotes_recibidos
        if foto.estado == ERROR:
            self._cambiar_estado(CERRANDO)
            self._esperar_tras_fallo(foto.mensaje_error or "", time.perf_counter() + ESPERA_FALLO_S)
            return
        if foto.estado != EJECUTANDO:
            self._terminar(foto.estado, foto.mensaje_error or "")
            return
        self._refrescar(foto.dias_completados)
        atrasado = foto.lotes_recibidos - lotes_antes >= MENSAJES_POR_SONDEO // 2
        self._programar(PAUSA_MS if atrasado else SONDEO_MS, self._paso_multiproceso)

    def _esperar_tras_fallo(self, mensaje: str, limite: float) -> None:
        """Espera sin congelar: un trabajador muerto a la fuerza puede dejar a los demás bloqueados en la cola."""
        self._pendiente = None
        vivos = self._trabajadores_vivos(self._coordinador.pids)
        if vivos and time.perf_counter() < limite:
            self._programar(SONDEO_MS, lambda: self._esperar_tras_fallo(mensaje, limite))
            return
        for proceso in vivos:
            proceso.terminate()
        self._terminar(ERROR, mensaje)

    def _terminar(self, estado: str, mensaje_error: str = "") -> None:
        coordinador = self._coordinador
        acumulador = (self._secuencial or coordinador).acumulador
        self._liberar_procesos()
        segundos = time.perf_counter() - self._inicio  # incluye el cierre de procesos, como en los experimentos
        self._secuencial = None
        if coordinador is not None and coordinador.estado == ERROR:  # cerrar() revisa los códigos de salida
            estado, mensaje_error = ERROR, mensaje_error or coordinador.mensaje_error
        self._pintar_progreso(acumulador.jornadas)
        self.texto_tiempo.set(numero(segundos, 3, "s"))
        if estado == ERROR:
            self._mostrar_fallo(mensaje_error)
        else:
            self._mostrar_resultados(acumulador)
        if estado == COMPLETADA:
            self.ultimas[self.modo] = Corrida(self.modo, self.config, acumulador, segundos)
            self._mostrar_comparacion()
        self._cambiar_estado(estado)

    def _liberar_procesos(self) -> None:
        if self._coordinador is not None:
            coordinador, self._coordinador = self._coordinador, None
            coordinador.cancelar()
            try:
                coordinador.cerrar()
            except Exception:
                traceback.print_exc()
            for proceso in self._trabajadores_vivos(coordinador.pids):
                proceso.terminate()
                proceso.join(timeout=1.0)

    @staticmethod
    def _trabajadores_vivos(pids) -> list:
        return [p for p in multiprocessing.active_children() if p.pid in pids]

    def _error_inesperado(self, tipo, valor, traza) -> None:
        """Una excepción en un callback no debe dejar la ventana bloqueada ni procesos vivos."""
        if issubclass(tipo, KeyboardInterrupt):
            self.cerrar()
            return
        traceback.print_exception(tipo, valor, traza)
        self._olvidar_pendiente()
        self._secuencial = None
        self._liberar_procesos()
        self._mostrar_error(f"Error inesperado: {valor}")
        self._cambiar_estado(ERROR)

    # --- construcción de la ventana ---

    def _construir(self) -> None:
        marco = ttk.Frame(self.raiz, padding=16)
        marco.grid(sticky="nsew")
        self.raiz.columnconfigure(0, weight=1)
        self.raiz.rowconfigure(0, weight=1)
        marco.columnconfigure(1, weight=1)
        marco.rowconfigure(0, weight=1)
        izquierda = ttk.Frame(marco)
        izquierda.grid(row=0, column=0, sticky="n", padx=(0, 16))
        derecha = ttk.Frame(marco)
        derecha.grid(row=0, column=1, sticky="nsew")
        derecha.columnconfigure(0, weight=1)
        self._construir_formulario(izquierda)
        self._construir_seguimiento(derecha)
        self._construir_resultados(derecha)
        self._construir_comparacion(derecha)
        self.texto_error = tk.StringVar()
        ttk.Label(marco, textvariable=self.texto_error, foreground=ROJO, wraplength=820,
                  justify="left").grid(row=1, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self.raiz.update_idletasks()
        self.raiz.minsize(self.raiz.winfo_reqwidth(), self.raiz.winfo_reqheight())

    def _construir_formulario(self, padre) -> None:
        marco = ttk.LabelFrame(padre, text="Parámetros", padding=10)
        marco.grid(sticky="ew")
        self.textos: dict[str, tk.StringVar] = {}
        self.entradas: dict[str, ttk.Entry] = {}
        for fila, (clave, etiqueta) in enumerate(CAMPOS.items()):
            ttk.Label(marco, text=etiqueta).grid(row=fila, column=0, sticky="w", pady=3)
            self.textos[clave] = tk.StringVar()
            self.entradas[clave] = ttk.Entry(marco, textvariable=self.textos[clave], width=10, justify="right")
            self.entradas[clave].grid(row=fila, column=1, padx=(10, 0), pady=3)
        ttk.Label(marco, text="Trabajadores no aplica en secuencial.\nRutas, horarios y costos vienen del JSON.",
                  justify="left").grid(row=len(CAMPOS), column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.boton_secuencial = ttk.Button(padre, text="Ejecutar secuencial", command=self.iniciar_secuencial)
        self.boton_multiproceso = ttk.Button(padre, text="Ejecutar multiproceso", command=self.iniciar_multiproceso)
        self.boton_cancelar = ttk.Button(padre, text="Cancelar", command=self.cancelar)
        for boton in (self.boton_secuencial, self.boton_multiproceso, self.boton_cancelar):
            boton.grid(sticky="ew", pady=(8, 0))

    def _construir_seguimiento(self, padre) -> None:
        marco = ttk.LabelFrame(padre, text="Ejecución", padding=10)
        marco.grid(sticky="ew")
        marco.columnconfigure(1, weight=1)
        self.progreso = ttk.Progressbar(marco, maximum=100)
        self.progreso.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        self.texto_progreso, self.texto_estado, self.texto_modo, self.texto_pids, self.texto_tiempo = (
            tk.StringVar(value="-") for _ in range(5))
        filas = (("Progreso", self.texto_progreso), ("Estado", self.texto_estado), ("Modo", self.texto_modo),
                 ("PID de los trabajadores", self.texto_pids), ("Tiempo", self.texto_tiempo))
        for fila, (etiqueta, texto) in enumerate(filas, start=1):
            ttk.Label(marco, text=etiqueta).grid(row=fila, column=0, sticky="nw", padx=(0, 16))
            ttk.Label(marco, textvariable=texto, wraplength=380).grid(row=fila, column=1, sticky="w")

    def _construir_resultados(self, padre) -> None:
        marco = ttk.LabelFrame(padre, text="Resultados", padding=10)
        marco.grid(sticky="ew", pady=(10, 0))
        marco.columnconfigure(0, weight=1)
        self.tabla_resultados = ttk.Treeview(marco, columns=("indicador", "valor"), show="headings",
                                             height=8, selectmode="none")
        for columna, titulo, ancho in (("indicador", "Indicador", 240), ("valor", "Valor", 330)):
            self.tabla_resultados.heading(columna, text=titulo, anchor="w")
            self.tabla_resultados.column(columna, width=ancho, anchor="w")
        self.tabla_resultados.grid(sticky="ew")

    def _construir_comparacion(self, padre) -> None:
        marco = ttk.LabelFrame(padre, text="Comparación (última corrida completa de cada modo)", padding=10)
        marco.grid(sticky="ew", pady=(10, 0))
        marco.columnconfigure(0, weight=1)
        columnas = (("modo", "Modo", 120), ("dias", "Días", 90), ("semilla", "Semilla", 80),
                    ("procesos", "Trabajadores", 100), ("tiempo", "Tiempo", 90), ("ritmo", "Días/s", 90))
        self.tabla_comparacion = ttk.Treeview(marco, columns=[c[0] for c in columnas], show="headings",
                                              height=2, selectmode="none")
        for columna, titulo, ancho in columnas:
            lado = "w" if columna == "modo" else "e"
            self.tabla_comparacion.heading(columna, text=titulo, anchor=lado)
            self.tabla_comparacion.column(columna, width=ancho, anchor=lado)
        self.tabla_comparacion.grid(sticky="ew")
        self.texto_comparacion = tk.StringVar(value=comparar(None, None))
        ttk.Label(marco, textvariable=self.texto_comparacion).grid(sticky="w", pady=(6, 0))

    # --- actualización de la ventana ---

    def _cambiar_estado(self, estado: str) -> None:
        self.estado = estado
        self.texto_estado.set(estado)
        self._actualizar_controles()

    def _actualizar_controles(self) -> None:
        libre = not self.ocupada and self.base is not None
        for control in (*self.entradas.values(), self.boton_secuencial, self.boton_multiproceso):
            control.state(["!disabled" if libre else "disabled"])
        self.boton_cancelar.state(["!disabled" if self.estado == EJECUTANDO else "disabled"])

    def _refrescar(self, dias: int) -> None:
        ahora = time.perf_counter()
        if ahora - self._ultimo_refresco >= REFRESCO_S:
            self._ultimo_refresco = ahora
            self._pintar_progreso(dias)
            self.texto_tiempo.set(numero(ahora - self._inicio, 1, "s"))

    def _pintar_progreso(self, dias: int) -> None:
        porcentaje = 100 * dias / self.config.dias
        self.progreso["value"] = porcentaje
        self.texto_progreso.set(f"{numero(porcentaje, 1, '%')} ({numero(dias)} de {numero(self.config.dias)} días)")

    def _limpiar_resultados(self) -> None:
        self._lotes = 0
        self.tabla_resultados.delete(*self.tabla_resultados.get_children())
        es_multi = self.modo == MULTIPROCESO
        lote = f"lote {self.config.tamano_lote}"
        detalle = f"{self.config.trabajadores} trabajadores, {lote}" if es_multi else f"{lote} (no aplica)"
        self.texto_modo.set(f"{self.modo}, {detalle}, semilla {self.config.semilla_base}")
        self.texto_pids.set("-" if es_multi else "no aplica")
        self.texto_tiempo.set("-")

    def _mostrar_resultados(self, acumulador) -> None:
        for fila in filas_indicadores(acumulador, self.config):
            self.tabla_resultados.insert("", "end", values=fila)

    def _mostrar_comparacion(self) -> None:
        self.tabla_comparacion.delete(*self.tabla_comparacion.get_children())
        for modo in (SECUENCIAL, MULTIPROCESO):
            corrida = self.ultimas.get(modo)
            if corrida is not None:
                self.tabla_comparacion.insert("", "end", values=(
                    modo, numero(corrida.config.dias), corrida.config.semilla_base,
                    corrida.procesos if modo == MULTIPROCESO else "no aplica",
                    numero(corrida.segundos, 3, "s"), numero(corrida.config.dias / corrida.segundos)))
        self.texto_comparacion.set(comparar(self.ultimas.get(SECUENCIAL), self.ultimas.get(MULTIPROCESO)))

    def _mostrar_error(self, texto: str) -> None:
        self.texto_error.set(texto)

    def _mostrar_fallo(self, mensaje: str) -> None:
        """En la ventana va el resumen; el traceback completo del trabajador va a la terminal."""
        lineas = mensaje.strip().splitlines() or ["Fallo sin detalle."]
        self._mostrar_error(lineas[0] if len(lineas) == 1 else f"{lineas[0]} {lineas[-1]}")
        print(mensaje, file=sys.stderr)

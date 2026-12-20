import bisect
import multiprocessing
import queue
import time
from dataclasses import dataclass
from threading import Event
from typing import Optional

from distribucion.configuracion import ConfiguracionCaso
from distribucion.multiproceso import mensajes
from distribucion.multiproceso.mensajes import dividir_en_lotes
from distribucion.multiproceso.trabajador import trabajar
from distribucion.resultados import Acumulador

NUEVO = "nuevo"
EJECUTANDO = "ejecutando"
COMPLETADA = "completada"
CANCELADA = "cancelada"
ERROR = "error"

MENSAJES_POR_SONDEO = 500  # tope para no acaparar el bucle gráfico cuando llegan muchos lotes
LOTES_EN_COLA = 10_000  # se envían por tandas: macOS admite 32 767 mensajes y put() no debe bloquear la GUI
TIEMPO_CIERRE_S = 5.0
ESPERA_PREDETERMINADA_S = 0.05


class ErrorMultiproceso(RuntimeError):
    """Un trabajador falló o la consolidación encontró duplicados o faltantes."""


@dataclass(frozen=True)
class EstadoEjecucion:
    estado: str
    dias_completados: int
    dias_totales: int
    lotes_recibidos: int
    lotes_totales: int
    pids: tuple[int, ...]
    mensaje_error: Optional[str] = None


class CoordinadorMultiproceso:
    def __init__(self, config: ConfiguracionCaso) -> None:
        self.config = config
        self.acumulador = Acumulador()
        self.estado = NUEVO
        self.mensaje_error: Optional[str] = None
        self._objetivo = trabajar
        self._procesos: list = []
        self._tareas = self._resultados = self._evento = None
        self._lotes: list[tuple[int, int, int]] = []
        self._lotes_enviados = 0
        self._centinelas_enviados = False
        self._lotes_totales = 0
        self._lotes_recibidos = 0
        self._lotes_vistos: set[int] = set()
        self._rangos: list[tuple[int, int]] = []
        self._finalizados: set[int] = set()
        self._cancelado = False
        self._evento_activado = False
        self._cerrado = False

    @property
    def pids(self) -> tuple[int, ...]:
        return tuple(p.pid for p in self._procesos if p.pid is not None)

    @property
    def codigos_salida(self) -> tuple[Optional[int], ...]:
        return tuple(p.exitcode for p in self._procesos if p.pid is not None)

    def iniciar(self) -> None:
        """Crea contexto spawn, colas, evento y procesos; envía la primera tanda de lotes."""
        if self.estado != NUEVO:
            raise RuntimeError("El coordinador ya se inició; crear uno nuevo para otra ejecución.")
        contexto = multiprocessing.get_context("spawn")
        self._tareas, self._resultados, self._evento = contexto.Queue(), contexto.Queue(), contexto.Event()
        self._lotes = dividir_en_lotes(self.config.dias, self.config.tamano_lote)
        self._lotes_totales = len(self._lotes)
        self._despachar()
        config_dict = self.config.a_dict()
        self._procesos = [
            contexto.Process(target=self._objetivo, name=f"trabajador-{n + 1}", daemon=True,
                             args=(config_dict, self._tareas, self._resultados, self._evento))
            for n in range(self.config.trabajadores)
        ]
        self.estado = EJECUTANDO
        for proceso in self._procesos:
            proceso.start()

    def esperar(self, timeout: float = ESPERA_PREDETERMINADA_S) -> None:
        """Espera un mensaje hasta `timeout` sin ocupar CPU; para el ciclo sin GUI. La GUI usa sondear()."""
        if self.estado != EJECUTANDO:
            return
        try:
            self._procesar(self._resultados.get(timeout=timeout))
        except queue.Empty:
            pass

    def sondear(self) -> EstadoEjecucion:
        """No bloquea (get_nowait): consolida resultados, detecta errores y procesos caídos."""
        if self.estado == NUEVO:
            raise RuntimeError("Llamar a iniciar() antes de sondear().")
        if self.estado == EJECUTANDO:
            # foto previa: un proceso muerto ya dejó todos sus mensajes en la cola antes de morir
            muertos = [p for p in self._procesos if p.exitcode is not None]
            vaciada = self._vaciar_resultados(MENSAJES_POR_SONDEO)
            if not vaciada and any(p.pid not in self._finalizados for p in muertos):
                self._vaciar_resultados(None)  # no declarar caído a quien tiene su FIN aún sin leer
            self._revisar_muertos(muertos)
            self._evaluar_fin()
            self._despachar()
        return self._foto()

    def cancelar(self) -> None:
        """Pide detener el despacho; la cancelación llega al estado «cancelada» solo si faltaban días."""
        if self.estado == EJECUTANDO:
            self._cancelado = True
            self._detener_despacho()

    def cerrar(self) -> None:
        """Vacía la cola, join con tiempo y terminate() solo como último recurso."""
        if self._cerrado or self.estado == NUEVO:
            return
        self._cerrado = True
        self._detener_despacho()
        # si el sistema no dejó crear todos los procesos, los que no arrancaron no admiten join()
        self._procesos = [p for p in self._procesos if p.pid is not None]
        limite = time.monotonic() + TIEMPO_CIERRE_S
        while any(p.is_alive() for p in self._procesos) and time.monotonic() < limite:
            self._descartar(self._resultados)  # un join con la cola llena puede quedar colgado
            for proceso in self._procesos:
                proceso.join(timeout=0.02)
        for proceso in self._procesos:
            if proceso.is_alive():
                proceso.terminate()
                proceso.join(timeout=1.0)
        self._descartar(self._tareas)  # lotes que nunca se despacharon (cancelación)
        for cola in (self._tareas, self._resultados):
            cola.close()
            cola.cancel_join_thread()
        if self.estado == EJECUTANDO:
            self.estado = CANCELADA
        elif self.estado == COMPLETADA and any(self.codigos_salida):
            self._fallar(f"Un trabajador no cerró bien (códigos de salida {self.codigos_salida}).")

    def _despachar(self) -> None:
        """Mantiene la cola con trabajo sin llenarla; con el último lote van los centinelas."""
        if self.estado not in (NUEVO, EJECUTANDO) or self._centinelas_enviados:
            return
        hasta = min(self._lotes_recibidos + LOTES_EN_COLA, self._lotes_totales)
        for lote_id, dia_inicio, dia_fin in self._lotes[self._lotes_enviados:hasta]:
            self._tareas.put((mensajes.LOTE, lote_id, dia_inicio, dia_fin))
        self._lotes_enviados = max(self._lotes_enviados, hasta)
        if self._lotes_enviados == self._lotes_totales:
            self._enviar_centinelas()

    def _enviar_centinelas(self) -> None:
        if not self._centinelas_enviados:
            self._centinelas_enviados = True
            for _ in range(self.config.trabajadores):
                self._tareas.put(None)

    def _detener_despacho(self) -> None:
        """No salen más lotes; los centinelas despiertan a quien esté esperando una tarea."""
        self._activar_evento()
        self._enviar_centinelas()

    def _activar_evento(self) -> None:
        """Como Event.set(), pero sin esperar nunca. set() toma el candado interno del evento, y un trabajador
        matado (kill -9) mientras consultaba is_set() lo deja tomado para siempre. Basta con marcar la bandera:
        nadie hace wait() sobre este evento, los trabajadores solo consultan is_set()."""
        if not self._evento_activado:
            self._evento_activado = True
            self._evento._flag.release()

    def _foto(self) -> EstadoEjecucion:
        return EstadoEjecucion(
            estado=self.estado, dias_completados=self.acumulador.jornadas, dias_totales=self.config.dias,
            lotes_recibidos=self._lotes_recibidos, lotes_totales=self._lotes_totales,
            pids=self.pids, mensaje_error=self.mensaje_error)

    @staticmethod
    def _descartar(cola) -> None:
        while True:
            try:
                cola.get_nowait()
            except (queue.Empty, OSError, ValueError):
                return

    def _vaciar_resultados(self, tope: Optional[int]) -> bool:
        """Consume mensajes sin bloquear; True si la cola quedó vacía, False si se cortó por el tope."""
        leidos = 0
        while tope is None or leidos < tope:
            try:
                mensaje = self._resultados.get_nowait()
            except queue.Empty:
                return True
            self._procesar(mensaje)
            leidos += 1
        return False

    def _procesar(self, mensaje: tuple) -> None:
        tipo = mensaje[0]
        if tipo == mensajes.RESULTADO:
            self._consolidar(*mensaje[1:])
        elif tipo == mensajes.FIN:
            self._finalizados.add(mensaje[1])
        elif tipo == mensajes.ERROR:
            _, pid, lote_id, texto = mensaje
            self._fallar(f"Trabajador {pid} falló en el lote {lote_id}:\n{texto}", causa_raiz=True)

    def _consolidar(self, lote_id: int, pid: int, dia_inicio: int, dias_hechos: int, datos: dict) -> None:
        dia_fin = dia_inicio + dias_hechos
        posicion = bisect.bisect_left(self._rangos, (dia_inicio, dia_fin))
        vecinos = self._rangos[max(0, posicion - 1):posicion + 1]
        if lote_id in self._lotes_vistos or any(i < dia_fin and dia_inicio < f for i, f in vecinos):
            self._fallar(f"Resultado duplicado o solapado: lote {lote_id}, días [{dia_inicio}, {dia_fin}).")
            return
        self._lotes_vistos.add(lote_id)
        self._rangos.insert(posicion, (dia_inicio, dia_fin))
        self.acumulador.sumar(Acumulador.desde_dict(datos))
        self._lotes_recibidos += 1

    def _revisar_muertos(self, muertos: list) -> None:
        if self.estado != EJECUTANDO:
            return
        for proceso in muertos:
            if proceso.pid not in self._finalizados:
                self._fallar(f"El proceso {proceso.pid} terminó sin avisar (código de salida {proceso.exitcode}).")
                return

    def _fallar(self, texto: str, causa_raiz: bool = False) -> None:
        if self.estado == ERROR and not causa_raiz:  # el traceback del trabajador reemplaza al aviso genérico
            return
        self.estado, self.mensaje_error = ERROR, texto
        if not self._cerrado:
            self._detener_despacho()  # que los demás trabajadores dejen de gastar CPU

    def _evaluar_fin(self) -> None:
        if self.estado != EJECUTANDO or len(self._finalizados) < len(self._procesos):
            return
        completo = self.acumulador.rangos == [(0, self.config.dias)]  # sin huecos ni días de más
        if completo:
            self.estado = COMPLETADA
        elif self._cancelado:
            self.estado = CANCELADA
        else:
            self._fallar("Los trabajadores terminaron pero faltan jornadas por consolidar.")


def ejecutar_multiproceso(config: ConfiguracionCaso, cancelar: Optional[Event] = None) -> Acumulador:
    """Versión sin GUI: ciclo sobre sondear(); si `cancelar` se activa, cancela y devuelve lo completado."""
    coordinador = CoordinadorMultiproceso(config)
    try:
        coordinador.iniciar()
        while True:
            if cancelar is not None and cancelar.is_set():
                coordinador.cancelar()
            coordinador.esperar()
            estado = coordinador.sondear()
            if estado.estado != EJECUTANDO:
                break
    finally:
        coordinador.cerrar()
    if coordinador.estado == ERROR:
        raise ErrorMultiproceso(coordinador.mensaje_error)
    return coordinador.acumulador

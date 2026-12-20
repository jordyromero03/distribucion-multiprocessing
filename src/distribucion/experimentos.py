import csv
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

from distribucion.configuracion import ConfiguracionCaso, cargar_caso
from distribucion.resultados import Acumulador, Indicadores
from distribucion.secuencial import ejecutar_secuencial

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


def _commit_actual() -> str:
    try:
        salida = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                                text=True, check=True, cwd=Path(__file__).resolve().parent)
        sucio = subprocess.run(["git", "status", "--porcelain", "--", "src"], capture_output=True,
                               text=True, check=True, cwd=Path(__file__).resolve().parent).stdout.strip()
        return salida.stdout.strip() + ("-modificado" if sucio else "")
    except (OSError, subprocess.CalledProcessError):
        return "desconocido"


def _correr(config: ConfiguracionCaso, modo: str) -> tuple[Acumulador, float]:
    """Mide solo preparación + cálculo + consolidación (y cierre de procesos); el JSON ya está leído."""
    if modo == "secuencial":
        inicio = time.perf_counter()
        acumulador = ejecutar_secuencial(config)
        return acumulador, time.perf_counter() - inicio
    from distribucion.multiproceso.coordinador import ejecutar_multiproceso
    inicio = time.perf_counter()
    acumulador = ejecutar_multiproceso(config)
    return acumulador, time.perf_counter() - inicio


def fila_csv(config: ConfiguracionCaso, modo: str, trabajadores: int, repeticion: int,
             acumulador: Acumulador, segundos: float, commit: str) -> dict:
    ind = Indicadores.desde(acumulador, config)
    completa = acumulador.rangos == [(0, config.dias)]
    return {
        "tamano": config.dias, "modo": modo, "trabajadores": trabajadores,
        "lote": config.tamano_lote, "semilla": config.semilla_base,
        "probabilidad": config.probabilidad_incidente,
        "demora": config.demora_incidente_minutos,
        "repeticion": repeticion, "dias_completados": acumulador.jornadas,
        "segundos": f"{segundos:.6f}",
        "estado": "completada" if completa else "incompleta",
        "entregas_puntuales_pct": f"{ind.entregas_puntuales_pct:.6f}",
        "jornadas_puntuales_pct": f"{ind.jornadas_puntuales_pct:.6f}",
        "retraso_promedio_min": f"{ind.retraso_promedio_entrega_min:.6f}",
        "costo_promedio_usd": f"{ind.costo_promedio_diario_usd:.6f}",
        "commit": commit,
    }


def ejecutar_experimentos(ruta_json: str, salida_csv: str) -> None:
    """18 corridas, una configuración a la vez; mide con time.perf_counter()."""
    base = cargar_caso(ruta_json).con(semilla_base=SEMILLA, tamano_lote=LOTE)
    commit = _commit_actual()
    Path(salida_csv).parent.mkdir(parents=True, exist_ok=True)
    with open(salida_csv, "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS_CSV)
        escritor.writeheader()
        for tamano in TAMANOS:
            for modo, trabajadores in MODOS:
                config = base.con(dias=tamano, trabajadores=max(1, trabajadores))
                for repeticion in range(1, REPETICIONES + 1):
                    acumulador, segundos = _correr(config, modo)
                    escritor.writerow(fila_csv(config, modo, trabajadores, repeticion, acumulador, segundos, commit))
                    archivo.flush()
                    print(f"{tamano:>7} {modo:<12} p={trabajadores} rep {repeticion}: {segundos:.4f} s",
                          flush=True)


def _leer(ruta: str) -> str:
    try:
        return Path(ruta).read_text(encoding="utf-8")
    except OSError:
        return ""


def _cpu() -> tuple[str, int, int]:
    modelo, fisicos = platform.processor() or platform.machine(), set()
    nucleo = paquete = None
    if platform.system() == "Darwin":  # platform.processor() solo dice «arm»
        try:
            modelo = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True,
                                    text=True, check=True).stdout.strip() or modelo
        except (OSError, subprocess.CalledProcessError):
            pass
    for linea in _leer("/proc/cpuinfo").splitlines():
        clave, _, valor = linea.partition(":")
        clave, valor = clave.strip(), valor.strip()
        if clave == "model name":
            modelo = valor
        elif clave == "physical id":
            paquete = valor
        elif clave == "core id":
            nucleo = valor
            fisicos.add((paquete, nucleo))
    try:
        import psutil
        n_fisicos = psutil.cpu_count(logical=False) or len(fisicos)
    except ImportError:
        n_fisicos = len(fisicos) or os.cpu_count()
    return modelo, n_fisicos, os.cpu_count()


def _ram_gb() -> str:
    try:
        import psutil
        return f"{psutil.virtual_memory().total / 2**30:.1f} GiB"
    except ImportError:
        for linea in _leer("/proc/meminfo").splitlines():
            if linea.startswith("MemTotal"):
                return f"{int(linea.split()[1]) / 2**20:.1f} GiB"
    return "desconocida"


MEDICION_SIN_GUI = ("sin GUI, desde `python -m distribucion experimentos`; "
                    "el tiempo excluye leer el JSON y escribir el CSV.")


def escribir_equipo(salida_txt: str) -> None:
    """Entorno de medición: lo pide la guía para que la comparación sea reproducible."""
    escribir_equipo_con(salida_txt, MEDICION_SIN_GUI)


def escribir_equipo_con(salida_txt: str, medicion: str) -> None:
    try:
        import tkinter
        version_tk = tkinter.Tcl().eval("info patchlevel")
    except ImportError:
        version_tk = "no disponible"
    try:
        import matplotlib
        version_mpl = matplotlib.__version__
    except ImportError:
        version_mpl = "no instalado"
    modelo, fisicos, logicos = _cpu()
    lineas = [
        f"Fecha: {time.strftime('%Y-%m-%d %H:%M:%S %z')}",
        f"SO: {platform.system()} {platform.release()} ({platform.platform()})",
        f"CPU: {modelo}",
        f"Núcleos físicos: {fisicos}",
        f"Núcleos lógicos: {logicos}",
        f"RAM: {_ram_gb()}",
        f"Python: {sys.version.split()[0]} ({platform.python_implementation()})",
        f"Tk: {version_tk}",
        f"matplotlib: {version_mpl}",
        "Método de inicio de procesos: spawn (multiprocessing.get_context('spawn'))",
        f"Medición: {medicion}",
        f"Commit medido: {_commit_actual()}",
    ]
    Path(salida_txt).parent.mkdir(parents=True, exist_ok=True)
    Path(salida_txt).write_text("\n".join(lineas) + "\n", encoding="utf-8")

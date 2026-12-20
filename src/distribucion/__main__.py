import argparse
import signal
import sys
import threading
import time
from pathlib import Path

from distribucion.configuracion import ErrorConfiguracion, cargar_caso

RUTA_JSON_POR_DEFECTO = str(Path(__file__).resolve().parents[2] / "datos" / "caso_distribucion.json")

EXITO, FALLO, PARAMETROS_INVALIDOS, CANCELADO = 0, 1, 2, 130


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="distribucion", description="Simulación de distribución urbana, secuencial o con multiprocessing.")
    parser.add_argument("--caso", default=RUTA_JSON_POR_DEFECTO, help="JSON del caso (va antes de la orden)")
    sub = parser.add_subparsers(dest="orden", required=True)
    for nombre, ayuda in (("secuencial", "simula en un solo proceso"),
                          ("multiproceso", "reparte los días en lotes entre varios procesos")):
        p = sub.add_parser(nombre, help=ayuda)
        p.add_argument("--dias", type=int)
        p.add_argument("--semilla", type=int, dest="semilla_base")
        p.add_argument("--lote", type=int, dest="tamano_lote")
        p.add_argument("--probabilidad", type=float, dest="probabilidad_incidente")
        p.add_argument("--demora", type=int, dest="demora_incidente_minutos")
        if nombre == "multiproceso":
            p.add_argument("--trabajadores", type=int)
    sub.add_parser("gui", help="abre la ventana")
    exp = sub.add_parser("experimentos", help="18 corridas medidas; también escribe equipo.txt junto al CSV")
    exp.add_argument("--salida", default="resultados/mediciones.csv")
    exp.add_argument("--forzar", action="store_true", help="reemplaza el CSV si ya existe")
    return parser


def _multiproceso(config, cancelar):
    """Como ejecutar_multiproceso, pero los trabajadores ignoran Ctrl+C: lo atiende solo el principal."""
    from distribucion.multiproceso.coordinador import (
        EJECUTANDO, ERROR, CoordinadorMultiproceso, ErrorMultiproceso)
    coordinador = CoordinadorMultiproceso(config)
    anterior = signal.signal(signal.SIGINT, signal.SIG_IGN)  # los procesos nuevos heredan «ignorar»
    try:
        coordinador.iniciar()
        signal.signal(signal.SIGINT, anterior)
        while coordinador.sondear().estado == EJECUTANDO:
            if cancelar.is_set():
                coordinador.cancelar()
            coordinador.esperar()
    finally:
        signal.signal(signal.SIGINT, anterior)
        coordinador.cerrar()
    if coordinador.estado == ERROR:
        raise ErrorMultiproceso(coordinador.mensaje_error)
    return coordinador.acumulador


def _simular(args) -> int:
    from distribucion.limites import validar_reparto
    from distribucion.presentacion import filas_indicadores, numero
    from distribucion.secuencial import ejecutar_secuencial
    claves = ("dias", "semilla_base", "tamano_lote", "probabilidad_incidente",
              "demora_incidente_minutos", "trabajadores")
    cambios = {c: getattr(args, c) for c in claves if getattr(args, c, None) is not None}
    config = cargar_caso(args.caso).con(**cambios)
    es_multi = args.orden == "multiproceso"
    if es_multi:
        validar_reparto(config)

    cancelar = threading.Event()
    anterior = signal.signal(signal.SIGINT, lambda *_: cancelar.set())
    try:
        inicio = time.perf_counter()
        acumulador = (_multiproceso if es_multi else ejecutar_secuencial)(config, cancelar)
        segundos = time.perf_counter() - inicio
    finally:
        signal.signal(signal.SIGINT, anterior)

    completa = acumulador.jornadas == config.dias
    filas = [("Estado", "completada" if completa else "cancelada"), ("Modo", args.orden)]
    if es_multi:
        filas += [("Trabajadores", str(config.trabajadores)), ("Días por lote", numero(config.tamano_lote))]
    filas += [("Semilla", str(config.semilla_base)), ("Tiempo", numero(segundos, 3, "s"))]
    filas += filas_indicadores(acumulador, config)
    ancho = max(len(etiqueta) for etiqueta, _ in filas)
    for etiqueta, valor in filas:
        print(f"{etiqueta:<{ancho}}  {valor}")
    return EXITO if completa else CANCELADO


def _experimentos(args) -> int:
    from distribucion.experimentos import ejecutar_experimentos, escribir_equipo
    salida = Path(args.salida)
    if salida.exists() and not args.forzar:
        print(f"Error: {salida} ya existe. Usar otra ruta con --salida o --forzar para reemplazarlo.",
              file=sys.stderr)
        return PARAMETROS_INVALIDOS
    cargar_caso(args.caso)  # que un JSON inválido no deje un CSV a medias
    ejecutar_experimentos(args.caso, str(salida))
    escribir_equipo(str(salida.with_name("equipo.txt")))
    return EXITO


def _gui(args) -> int:
    try:
        from distribucion.gui.app import AplicacionDistribucion
    except ImportError as error:
        print(f"Error: este Python no incluye Tkinter ({error}). Ver «Instalación» en README.md.", file=sys.stderr)
        return FALLO
    AplicacionDistribucion(args.caso).ejecutar()
    return EXITO


def main(argv=None) -> int:
    args = construir_parser().parse_args(argv)
    ordenes = {"gui": _gui, "experimentos": _experimentos}
    try:
        return ordenes.get(args.orden, _simular)(args)
    except ErrorConfiguracion as error:
        print(f"Error: {error}", file=sys.stderr)
        return PARAMETROS_INVALIDOS
    except KeyboardInterrupt:
        print("Interrumpido.", file=sys.stderr)
        return CANCELADO
    except (RuntimeError, OSError) as error:  # fallo de un trabajador o del sistema
        print(f"Error: {error}", file=sys.stderr)
        return FALLO


if __name__ == "__main__":
    sys.exit(main())

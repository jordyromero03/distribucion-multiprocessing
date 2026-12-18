import argparse
import sys

RUTA_JSON_POR_DEFECTO = "datos/caso_distribucion.json"


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="distribucion")
    parser.add_argument("--caso", default=RUTA_JSON_POR_DEFECTO)
    sub = parser.add_subparsers(dest="orden", required=True)
    for nombre in ("secuencial", "multiproceso"):
        p = sub.add_parser(nombre)
        p.add_argument("--dias", type=int)
        p.add_argument("--semilla", type=int)
        p.add_argument("--lote", type=int)
        if nombre == "multiproceso":
            p.add_argument("--trabajadores", type=int)
    sub.add_parser("gui")
    exp = sub.add_parser("experimentos")
    exp.add_argument("--salida", default="resultados/mediciones.csv")
    return parser


def main(argv=None) -> int:
    args = construir_parser().parse_args(argv)
    raise NotImplementedError(f"Bloque 3 (Andrés): orden «{args.orden}»")


if __name__ == "__main__":
    sys.exit(main())

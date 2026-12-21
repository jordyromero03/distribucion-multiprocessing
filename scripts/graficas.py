"""Bloque 1 (Michael): lee resultados/mediciones.csv y dibuja tiempo, aceleración S y eficiencia E.

Uso: python scripts/graficas.py [resultados/mediciones.csv]
Salidas en resultados/: metricas.csv, metricas.tex (tabla para el informe), tiempos.png, aceleracion.png, eficiencia.png
"""
import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INDICADORES = ("entregas_puntuales_pct", "jornadas_puntuales_pct", "retraso_promedio_min", "costo_promedio_usd")


def etiqueta(modo: str, trabajadores: int) -> str:
    return "Secuencial" if modo == "secuencial" else f"Multiproceso ({trabajadores})"


def leer(ruta: Path) -> list[dict]:
    with open(ruta, encoding="utf-8") as archivo:
        filas = list(csv.DictReader(archivo))
    if not filas:
        raise SystemExit(f"{ruta} está vacío")
    return filas


def verificar(filas: list[dict]) -> None:
    """Solo corridas completas cuentan, y los indicadores deben coincidir entre modos del mismo tamaño."""
    incompletas = [f for f in filas if f["estado"] != "completada"]
    if incompletas:
        raise SystemExit(f"Hay {len(incompletas)} corridas no completadas: no se usan para S ni E.")
    por_tamano = defaultdict(set)
    for f in filas:
        por_tamano[f["tamano"]].add(tuple(f[c] for c in INDICADORES))
    for tamano, distintos in por_tamano.items():
        if len(distintos) != 1:
            raise SystemExit(f"Indicadores distintos entre modos con N = {tamano}: se rompió la equivalencia.")
    esperadas = {(str(t), m, str(w), str(r)) for t in (10_000, 100_000)
                 for m, w in (("secuencial", 0), ("multiproceso", 1), ("multiproceso", 2))
                 for r in (1, 2, 3)}
    presentes = {(f["tamano"], f["modo"], f["trabajadores"], f["repeticion"]) for f in filas}
    faltan = sorted(esperadas - presentes)
    if faltan:
        print(f"ATENCIÓN: el CSV no tiene las 18 corridas de la guía (faltan {len(faltan)}); "
              "las tablas y gráficas NO sirven como resultado final.", file=sys.stderr)
    print(f"OK: {len(filas)} corridas completas; indicadores idénticos entre modos para cada N.")


def metricas(filas: list[dict]) -> list[dict]:
    grupos = defaultdict(list)
    for f in filas:
        grupos[(int(f["tamano"]), f["modo"], int(f["trabajadores"]))].append(float(f["segundos"]))
    salida = []
    for (tamano, modo, trabajadores), tiempos in sorted(grupos.items(), key=lambda g: (g[0][0], g[0][1] != "secuencial", g[0][2])):
        ts = statistics.mean(grupos[(tamano, "secuencial", 0)])
        promedio = statistics.mean(tiempos)
        p = max(1, trabajadores)
        s = ts / promedio if modo != "secuencial" else 1.0
        salida.append({
            "tamano": tamano, "modo": modo, "trabajadores": trabajadores, "repeticiones": len(tiempos),
            "tiempos_s": " ".join(f"{t:.6f}" for t in tiempos),
            "promedio_s": promedio, "min_s": min(tiempos), "max_s": max(tiempos),
            "rendimiento_dias_s": tamano / promedio,
            "aceleracion": s if modo != "secuencial" else None,
            "eficiencia": s / p if modo != "secuencial" else None,
        })
    return salida


def escribir_tablas(datos: list[dict], carpeta: Path) -> None:
    with open(carpeta / "metricas.csv", "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=list(datos[0]))
        escritor.writeheader()
        escritor.writerows(datos)
    numero = lambda x, d=4: "--" if x is None else f"{x:.{d}f}".replace(".", ",")  # noqa: E731
    lineas = [
        r"\begin{tabular}{rlrrrrrrrrr}", r"\toprule",
        r"$N$ & Modo & $T_1$ (s) & $T_2$ (s) & $T_3$ (s) & $\bar T$ (s) & mín (s) & máx (s) & Días/s & $S$ & $E$ \\", r"\midrule",
    ]
    for d in datos:
        miles = lambda x: f"{x:,.0f}".replace(",", r"\,")  # noqa: E731
        celdas = [miles(d["tamano"]), etiqueta(d["modo"], d["trabajadores"]),
                  *(numero(float(t)) for t in d["tiempos_s"].split()),
                  numero(d["promedio_s"]), numero(d["min_s"]), numero(d["max_s"]),
                  miles(d["rendimiento_dias_s"]), numero(d["aceleracion"], 3), numero(d["eficiencia"], 3)]
        lineas.append(" & ".join(celdas) + r" \\")
    lineas += [r"\bottomrule", r"\end{tabular}"]
    (carpeta / "metricas.tex").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def coma(x: float, d: int) -> str:
    return f"{x:.{d}f}".replace(".", ",")


def graficar(datos: list[dict], carpeta: Path) -> None:
    from matplotlib.ticker import FuncFormatter
    eje_coma = FuncFormatter(lambda y, _: f"{y:g}".replace(".", ","))
    tamanos = sorted({d["tamano"] for d in datos})
    series = sorted({(d["modo"], d["trabajadores"]) for d in datos}, key=lambda m: m[1])
    ancho = 0.8 / len(series)

    fig, ejes = plt.subplots(1, len(tamanos), figsize=(5 * len(tamanos), 4))
    for eje, tamano in zip(ejes, tamanos):
        filas = [next(d for d in datos if d["tamano"] == tamano and (d["modo"], d["trabajadores"]) == m) for m in series]
        nombres = [etiqueta(*m) for m in series]
        medias = [f["promedio_s"] for f in filas]
        errores = [[f["promedio_s"] - f["min_s"] for f in filas], [f["max_s"] - f["promedio_s"] for f in filas]]
        barras = eje.bar(nombres, medias, yerr=errores, capsize=4, color=["#5b6c7d", "#3f8f6b", "#c9772b"])
        eje.bar_label(barras, labels=[coma(m, 3) + " s" for m in medias], padding=3, fontsize=8)
        eje.yaxis.set_major_formatter(eje_coma)
        eje.set_title(f"N = {tamano:,} días".replace(",", " "))
        eje.set_ylabel("Tiempo promedio (s)")
        eje.tick_params(axis="x", labelsize=8)
        eje.margins(y=0.2)
    fig.suptitle("Tiempo de ejecución (promedio; barras: mín–máx de 3 repeticiones)")
    fig.tight_layout()
    fig.savefig(carpeta / "tiempos.png", dpi=150)
    plt.close(fig)

    paralelas = [m for m in series if m[0] != "secuencial"]
    for metrica, titulo, archivo, ideal in (
        ("aceleracion", "Aceleración S = Ts / Tp", "aceleracion.png", lambda p: p),
        ("eficiencia", "Eficiencia E = S / p", "eficiencia.png", lambda p: 1),
    ):
        fig, eje = plt.subplots(figsize=(6, 4))
        for i, m in enumerate(paralelas):
            valores = [next(d[metrica] for d in datos if d["tamano"] == t and (d["modo"], d["trabajadores"]) == m) for t in tamanos]
            posiciones = [j + (i - (len(paralelas) - 1) / 2) * ancho for j in range(len(tamanos))]
            barras = eje.bar(posiciones, valores, ancho, label=etiqueta(*m), color=["#3f8f6b", "#c9772b"][i % 2])
            eje.bar_label(barras, labels=[coma(v, 2) for v in valores], padding=2, fontsize=8)
        eje.axhline(1.0, color="gray", linestyle="--", linewidth=1, label="Referencia 1,0")
        if metrica == "aceleracion":
            eje.axhline(2.0, color="gray", linestyle=":", linewidth=1, label="Ideal con 2 trabajadores")
        eje.set_xticks(range(len(tamanos)), [f"N = {t:,}".replace(",", " ") for t in tamanos])
        eje.set_title(titulo)
        eje.yaxis.set_major_formatter(eje_coma)
        eje.legend(fontsize=8)
        eje.margins(y=0.15)
        fig.tight_layout()
        fig.savefig(carpeta / archivo, dpi=150)
        plt.close(fig)


def main() -> None:
    ruta = Path(sys.argv[1] if len(sys.argv) > 1 else "resultados/mediciones.csv")
    filas = leer(ruta)
    verificar(filas)
    datos = metricas(filas)
    escribir_tablas(datos, ruta.parent)
    graficar(datos, ruta.parent)
    for d in datos:
        s = "--" if d["aceleracion"] is None else f"{d['aceleracion']:.3f}"
        e = "--" if d["eficiencia"] is None else f"{d['eficiencia']:.3f}"
        print(f"N={d['tamano']:>7} {etiqueta(d['modo'], d['trabajadores']):<17} "
              f"T={d['promedio_s']:.4f}s  días/s={d['rendimiento_dias_s']:,.0f}  S={s}  E={e}")


if __name__ == "__main__":
    main()

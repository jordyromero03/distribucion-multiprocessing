# Distribución urbana con multiprocessing

Práctica 04 · Computación Paralela · UPS. Simulación Monte Carlo de la distribución de dos vehículos
(12 entregas por jornada, Cuenca) en modo secuencial y con `multiprocessing`, con GUI en Tkinter.

Equipo: Michael Lata, Jordy Romero, Andrés Morocho. El reparto está en [PLAN.md](PLAN.md).

**Versión evaluada:** el commit marcado con la etiqueta `entrega` (`git show entrega`); su hash también está en el informe. Su carpeta `src/` es idéntica a la del commit medido `5b6cc91` (`git diff 5b6cc91 entrega -- src` no muestra nada): después de medir solo cambiaron pruebas, documentación, resultados e informe.

![Ventana con la comparación de los dos modos](resultados/validacion/gui-4-multiproceso-comparacion.png)

## Requisitos

- **Python 3.11 o superior con Tkinter.** Probado con 3.13.18 (macOS, Tk 9.1) y 3.14.10 (Linux, Tk 8.6): con la misma semilla dan los mismos indicadores. Para comparar tiempos, usar siempre la misma versión.
- Bibliotecas de `requirements.txt`, con versión exacta: `pytest` 9.2.0 (pruebas), `matplotlib` 3.11.2 (gráficas) y `psutil` 7.2.2 (datos del equipo). La simulación y la ventana solo usan la biblioteca estándar.

Comprobar Tkinter con `python3 -m tkinter` (debe abrir una ventana pequeña). Si falta:

| Sistema | Instalación |
|---|---|
| macOS (Homebrew) | `brew install python-tk@3.13` (la misma versión que el Python usado) |
| Debian / Ubuntu | `sudo apt install python3-tk python3-venv` |
| Arch / CachyOS | `sudo pacman -S tk` |
| Windows | Viene con el instalador de python.org |

## Instalación

```bash
git clone https://github.com/jordyromero03/distribucion-multiprocessing.git
cd distribucion-multiprocessing
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=src
```

En Windows (PowerShell), las tres líneas equivalentes son `py -m venv .venv`, `.venv\Scripts\Activate.ps1` y `$env:PYTHONPATH = "src"`.
Si se abre otra terminal hay que volver a activar el entorno y definir `PYTHONPATH`.

## Uso

```bash
python -m distribucion gui
python -m distribucion secuencial --dias 10000
python -m distribucion multiproceso --dias 100000 --trabajadores 2 --lote 100
```

| Opción | Significado | Valor inicial (del JSON) |
|---|---|---|
| `--dias` | Jornadas a simular | 10000 |
| `--semilla` | Semilla base; el día `k` usa `semilla + k` | 2026 |
| `--trabajadores` | Procesos (solo en `multiproceso`, máximo 64) | 2 |
| `--lote` | Días por lote | 100 |
| `--probabilidad` | Probabilidad de incidente por tramo, de 0 a 1 | 0.10 |
| `--demora` | Minutos que suma un incidente | 20 |

Otro caso: `python -m distribucion --caso otro.json secuencial` (la opción va antes de la orden). Rutas, horarios y costos solo se cambian en `datos/caso_distribucion.json`.

`Ctrl+C` cancela y muestra las jornadas completadas. Códigos de salida: 0 completada, 1 fallo, 2 parámetros inválidos, 130 cancelada.

## Pruebas

```bash
pytest
```

Las pruebas de la GUI abren y cierran ventanas durante cerca de un minuto; conviene no usar el equipo mientras tanto; en un equipo sin pantalla se omiten.
La tabla de validaciones está en [docs/VALIDACION.md](docs/VALIDACION.md), la salida completa en `resultados/validacion.txt` y las capturas en `resultados/validacion/`.

## Repetir los experimentos

Son 18 corridas: 10 000 y 100 000 días, tres modos y tres repeticiones. La guía pide medir la **aplicación con GUI**: `--gui` abre la ventana y hace
las corridas con sus campos y botones, una a la vez. Conviene cerrar los programas pesados, enchufar la laptop y no usar el equipo mientras mide (cerca de un minuto).

```bash
python -m distribucion experimentos --gui --salida mis_resultados/mediciones.csv
python scripts/graficas.py mis_resultados/mediciones.csv
```

La primera orden escribe el CSV y `equipo.txt`; la segunda, las tablas y gráficas en la misma carpeta. Sin `--gui` se mide sin ventana.
La orden no reemplaza un CSV existente salvo que se agregue `--forzar`.

| Carpeta | Medición |
|---|---|
| `resultados/` | **Oficial del informe**: con GUI, Apple M1, macOS, Python 3.13.18, commit `5b6cc91` |
| `resultados/sin_gui_m1/` | Referencia sin GUI en el mismo equipo, para separar el costo de la ventana |
| `resultados/sin_gui/` | Primera serie sin GUI (Michael): Intel i7-13650HX, Linux, Python 3.14.10, commit `d5fceb3` |

## Informe

```bash
cd informe && tectonic informe.tex
```

También compila con `latexmk -pdf informe.tex`. El resultado es `informe/informe.pdf`.

## Estructura

| Ruta | Contenido |
|---|---|
| `src/distribucion/configuracion.py`, `modelo.py`, `simulador.py`, `resultados.py` | Caso, reglas de una jornada, acumulador e indicadores |
| `src/distribucion/secuencial.py` | Referencia secuencial por bloques |
| `src/distribucion/multiproceso/` | Lotes, trabajador y coordinador (`Process`, `Queue`, `Event`) |
| `src/distribucion/gui/` | Ventana (`app.py`), formulario sin widgets (`formulario.py`), medición con GUI (`mediciones.py`) y App Nap de macOS (`macos.py`) |
| `src/distribucion/limites.py`, `arranque.py`, `presentacion.py` | Topes, arranque del multiproceso y textos comunes a la GUI y la terminal |
| `src/distribucion/experimentos.py`, `scripts/` | Mediciones y gráficas |
| `tests/` | Pruebas automáticas |

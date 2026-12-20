#!/usr/bin/env bash
# Bloque 1 (Michael): SO, CPU físicos/lógicos, RAM, versiones de Python y Tk, método de inicio → resultados/equipo.txt
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python}"
[ -x .venv/bin/python ] && PYTHON=.venv/bin/python
PYTHONPATH=src "$PYTHON" -c 'from distribucion.experimentos import escribir_equipo; escribir_equipo("resultados/equipo.txt")'
cat resultados/equipo.txt

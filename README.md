# Distribución urbana con multiprocessing

Práctica 04 · Computación Paralela · UPS. Simulación Monte Carlo de la distribución de dos vehículos
(12 entregas por jornada, Cuenca) en modo secuencial y con `multiprocessing`, con GUI en Tkinter.

Equipo: Michael Lata, Jordy Romero, Andrés Morocho. El reparto (igualado por esfuerzo, somos tres) está en [PLAN.md](PLAN.md).

## Estado

Esqueleto con las firmas congeladas. Cada bloque implementa sus archivos sin tocar las firmas
(`tests/test_firmas.py` falla si alguien las cambia).

## Instalación y ejecución (se completa en el Bloque 3)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=src python -m distribucion secuencial --dias 1000
PYTHONPATH=src python -m distribucion multiproceso --dias 1000 --trabajadores 2
PYTHONPATH=src python -m distribucion gui
pytest
```

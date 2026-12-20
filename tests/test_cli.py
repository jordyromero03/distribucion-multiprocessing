"""Bloque 3: órdenes de `python -m distribucion`."""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from distribucion.__main__ import main

RAIZ = Path(__file__).resolve().parents[1]


def _sin_tiempo_ni_modo(texto):
    ignorar = ("Tiempo", "Modo", "Trabajadores", "Días por lote")
    return [linea for linea in texto.splitlines() if not linea.startswith(ignorar)]


def test_ambos_modos_imprimen_los_mismos_indicadores(capsys):
    assert main(["secuencial", "--dias", "1000"]) == 0
    secuencial = capsys.readouterr().out
    assert main(["multiproceso", "--dias", "1000", "--trabajadores", "2", "--lote", "30"]) == 0
    assert _sin_tiempo_ni_modo(secuencial) == _sin_tiempo_ni_modo(capsys.readouterr().out)
    assert "1 000 de 1 000" in secuencial and "no se cumple (meta 95 %)" in secuencial


def test_probabilidad_y_demora_llegan_al_modelo(capsys):
    assert main(["secuencial", "--dias", "200", "--probabilidad", "1", "--demora", "200"]) == 0
    assert "Jornadas completamente puntuales  0,00 %" in capsys.readouterr().out


@pytest.mark.parametrize("argumentos", [
    ["secuencial", "--dias", "0"], ["secuencial", "--probabilidad", "1.5"],
    ["multiproceso", "--trabajadores", "-1"], ["multiproceso", "--trabajadores", "5000"],
    ["multiproceso", "--dias", "1000000000", "--lote", "1"], ["--caso", "no_existe.json", "secuencial"],
])
def test_parametros_invalidos_salen_con_mensaje(capsys, argumentos):
    assert main(argumentos) == 2
    captura = capsys.readouterr()
    assert captura.err.startswith("Error: ") and captura.out == ""


def test_experimentos_no_pisa_un_csv_existente(tmp_path, capsys):
    salida = tmp_path / "mediciones.csv"
    salida.write_text("original")
    assert main(["experimentos", "--salida", str(salida)]) == 2
    assert salida.read_text() == "original" and "--forzar" in capsys.readouterr().err


def test_experimentos_usa_el_arnes(tmp_path, monkeypatch):
    from distribucion import experimentos
    monkeypatch.setattr(experimentos, "TAMANOS", (50, 100))
    salida = tmp_path / "nueva" / "mediciones.csv"
    assert main(["experimentos", "--salida", str(salida)]) == 0
    assert len(salida.read_text().splitlines()) == 19  # encabezado + 18 corridas
    assert (salida.parent / "equipo.txt").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="señales POSIX")
@pytest.mark.parametrize("modo", ["secuencial", "multiproceso"])
def test_ctrl_c_muestra_lo_completado_y_cierra(modo, tmp_path):
    """Ctrl+C llega a todo el grupo de procesos, como en una terminal real; se lanza fuera del repo."""
    proceso = subprocess.Popen(
        [sys.executable, "-m", "distribucion", modo, "--dias", "3000000"], cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(RAIZ / "src")}, start_new_session=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(2)
    os.killpg(proceso.pid, signal.SIGINT)
    try:
        salida, errores = proceso.communicate(timeout=20)
    finally:
        if proceso.poll() is None:
            os.killpg(proceso.pid, signal.SIGKILL)
    assert proceso.returncode == 130, errores
    assert "cancelada" in salida and "no se evalúa" in salida and errores == ""
    with pytest.raises(ProcessLookupError):  # no queda nadie en el grupo
        os.killpg(proceso.pid, 0)

"""Validación 1 (Bloque 1, Michael): ruta mínima a mano con una entrega a las 12:00 y otra posterior."""
import pytest

pytestmark = pytest.mark.skip(reason="pendiente: Bloque 1")


def test_entrega_exactamente_a_las_12_es_puntual():
    """1 parada, viaje fijo y descarga fija, p = 0: 08:00 + viaje + descarga = 720 → puntual, retraso 0."""


def test_entrega_un_minuto_despues_es_tardia_y_penaliza():
    """Mismo caso con 721: retraso 1, costo = 2 × 60 + 15."""


def test_reloj_se_reinicia_a_las_8_en_cada_vehiculo():
    """V2 no hereda el reloj de V1."""

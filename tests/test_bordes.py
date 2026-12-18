"""Validación 4 (Bloque 2, Jordy): probabilidades extremas, cancelación, entrada inválida y cierre."""
import pytest

pytestmark = pytest.mark.skip(reason="pendiente: Bloques 1, 2 y 3")


def test_probabilidad_0_no_agrega_demora_de_incidente():
    """Reloj final = suma de viajes + descargas."""


def test_probabilidad_1_agrega_la_demora_en_cada_parada():
    """+20 min por parada (6 por vehículo)."""


def test_cancelar_a_mitad_deja_estado_cancelada_y_jornadas_completas():
    """El acumulador solo cuenta días completos; los trabajadores terminan."""


def test_json_ausente_o_invalido_lanza_error_configuracion():
    """Archivo inexistente, JSON roto, clave faltante, min > max, p fuera de 0–1."""


def test_parametros_invalidos_se_rechazan():
    """dias < 1, semilla < 0, trabajadores < 1, lote < 1, demora < 0."""


def test_no_quedan_procesos_vivos_tras_completar_cancelar_o_fallar():
    """multiprocessing.active_children() == [] y exitcode 0 en salida normal."""

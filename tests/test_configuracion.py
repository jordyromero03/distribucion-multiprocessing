"""Bloque 1 (Michael): lectura y validación del caso; los datos salen del JSON, no de constantes."""
import json

import pytest

from distribucion.configuracion import ConfiguracionCaso, ErrorConfiguracion, cargar_caso


@pytest.fixture
def datos(ruta_caso) -> dict:
    with open(ruta_caso, encoding="utf-8") as archivo:
        return json.load(archivo)


def escribir(tmp_path, contenido) -> str:
    ruta = tmp_path / "caso.json"
    ruta.write_text(contenido if isinstance(contenido, str) else json.dumps(contenido), encoding="utf-8")
    return str(ruta)


def test_carga_el_caso_original(ruta_caso):
    c = cargar_caso(ruta_caso)
    assert (c.hora_salida_min, c.hora_limite_min) == (480, 720)
    assert [r.vehiculo_id for r in c.rutas] == ["V1", "V2"]
    assert all(len(r.paradas) == 6 for r in c.rutas)
    assert c.rutas[1].paradas[0].viaje_min_minutos == 20


def test_ida_y_vuelta_por_dict(ruta_caso):
    c = cargar_caso(ruta_caso)
    assert ConfiguracionCaso.desde_dict(c.a_dict()) == c


def test_con_devuelve_copia_y_no_toca_la_original(ruta_caso):
    c = cargar_caso(ruta_caso)
    otra = c.con(dias=5)
    assert (c.dias, otra.dias) == (10_000, 5)


@pytest.mark.parametrize("cambio", [
    {"dias": 0}, {"semilla_base": -1}, {"trabajadores": 0}, {"tamano_lote": 0},
    {"probabilidad_incidente": 1.5}, {"probabilidad_incidente": -0.1},
    {"demora_incidente_minutos": -1}, {"dias": True}, {"dias": 2.5},
])
def test_parametros_invalidos(ruta_caso, cambio):
    with pytest.raises(ErrorConfiguracion):
        cargar_caso(ruta_caso).con(**cambio)


def test_archivo_ausente(tmp_path):
    with pytest.raises(ErrorConfiguracion, match="No existe"):
        cargar_caso(str(tmp_path / "no_hay.json"))


def test_json_roto(tmp_path):
    with pytest.raises(ErrorConfiguracion, match="JSON"):
        cargar_caso(escribir(tmp_path, "{ roto"))


def test_clave_faltante(tmp_path, datos):
    del datos["costo_vehiculo_usd"]
    with pytest.raises(ErrorConfiguracion, match="costo_vehiculo_usd"):
        cargar_caso(escribir(tmp_path, datos))


def test_viaje_min_mayor_que_max(tmp_path, datos):
    datos["rutas"][0]["paradas"][2]["viaje_min_minutos"] = 30
    with pytest.raises(ErrorConfiguracion, match="mínimo"):
        cargar_caso(escribir(tmp_path, datos))


def test_origen_no_encadenado(tmp_path, datos):
    datos["rutas"][1]["paradas"][3]["origen_id"] = "R01"
    with pytest.raises(ErrorConfiguracion, match="debería salir"):
        cargar_caso(escribir(tmp_path, datos))


def test_ruta_sin_seis_paradas(tmp_path, datos):
    datos["rutas"][0]["paradas"].pop()
    with pytest.raises(ErrorConfiguracion, match="6 paradas"):
        cargar_caso(escribir(tmp_path, datos))


def test_hora_mal_escrita(tmp_path, datos):
    datos["hora_limite"] = "doce"
    with pytest.raises(ErrorConfiguracion, match="HH:MM"):
        cargar_caso(escribir(tmp_path, datos))

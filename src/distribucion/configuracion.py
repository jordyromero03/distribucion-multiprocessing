import json
from dataclasses import dataclass, replace

from distribucion.modelo import Parada, Ruta

ORIGEN_RUTA = "DEP"
PARADAS_POR_VEHICULO = 6

CLAVES_ENTERAS = (
    "descarga_min_minutos", "descarga_max_minutos", "demora_incidente_minutos",
    "costo_vehiculo_usd", "penalizacion_entrega_tardia_usd",
    "dias", "semilla_base", "trabajadores", "tamano_lote",
)
CLAVES_REALES = ("probabilidad_incidente", "meta_jornadas_puntuales")


class ErrorConfiguracion(Exception):
    """El archivo del caso o un parámetro de la GUI no es válido; el mensaje se muestra tal cual."""


def _es_entero(valor) -> bool:
    # bool es subclase de int en Python; True no es una cantidad válida de días
    return isinstance(valor, int) and not isinstance(valor, bool)


def _es_real(valor) -> bool:
    return isinstance(valor, (int, float)) and not isinstance(valor, bool)


def _hora_a_minutos(texto, clave: str) -> int:
    try:
        horas, minutos = str(texto).split(":")
        h, m = int(horas), int(minutos)
    except ValueError:
        raise ErrorConfiguracion(f"«{clave}» debe tener formato HH:MM (llegó «{texto}»).") from None
    if not (0 <= h <= 23 and 0 <= m <= 59):
        raise ErrorConfiguracion(f"«{clave}» fuera de rango: «{texto}».")
    return h * 60 + m


def _minutos_a_hora(minutos: int) -> str:
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


@dataclass(frozen=True)
class ConfiguracionCaso:
    hora_salida_min: int
    hora_limite_min: int
    descarga_min_minutos: int
    descarga_max_minutos: int
    probabilidad_incidente: float
    demora_incidente_minutos: int
    costo_vehiculo_usd: int
    penalizacion_entrega_tardia_usd: int
    meta_jornadas_puntuales: float
    dias: int
    semilla_base: int
    trabajadores: int
    tamano_lote: int
    rutas: tuple[Ruta, ...]

    def con(self, **cambios) -> "ConfiguracionCaso":
        """Copia nueva con los cambios aplicados y revalidada; la original no se toca."""
        return replace(self, **cambios).validar()

    def validar(self) -> "ConfiguracionCaso":
        for clave in CLAVES_ENTERAS + ("hora_salida_min", "hora_limite_min"):
            if not _es_entero(getattr(self, clave)):
                raise ErrorConfiguracion(f"«{clave}» debe ser un número entero.")
        for clave in CLAVES_REALES:
            if not _es_real(getattr(self, clave)):
                raise ErrorConfiguracion(f"«{clave}» debe ser un número.")

        if self.hora_salida_min >= self.hora_limite_min:
            raise ErrorConfiguracion("La hora de salida debe ser anterior a la hora límite.")
        if self.descarga_min_minutos < 0 or self.descarga_min_minutos > self.descarga_max_minutos:
            raise ErrorConfiguracion("La descarga debe cumplir 0 ≤ mínimo ≤ máximo.")
        if not 0 <= self.probabilidad_incidente <= 1:
            raise ErrorConfiguracion("La probabilidad de incidente debe estar entre 0 y 1.")
        if not 0 <= self.meta_jornadas_puntuales <= 1:
            raise ErrorConfiguracion("La meta de jornadas puntuales debe estar entre 0 y 1.")
        minimos = {
            "demora_incidente_minutos": (0, "La demora por incidente no puede ser negativa."),
            "costo_vehiculo_usd": (0, "El costo por vehículo no puede ser negativo."),
            "penalizacion_entrega_tardia_usd": (0, "La penalización no puede ser negativa."),
            "dias": (1, "Los días deben ser al menos 1."),
            "semilla_base": (0, "La semilla no puede ser negativa."),
            "trabajadores": (1, "Debe haber al menos 1 trabajador."),
            "tamano_lote": (1, "El tamaño de lote debe ser al menos 1."),
        }
        for clave, (minimo, mensaje) in minimos.items():
            if getattr(self, clave) < minimo:
                raise ErrorConfiguracion(mensaje)

        if not self.rutas:
            raise ErrorConfiguracion("El caso no tiene rutas.")
        vistos = set()
        for ruta in self.rutas:
            if ruta.vehiculo_id in vistos:
                raise ErrorConfiguracion(f"Vehículo repetido: «{ruta.vehiculo_id}».")
            vistos.add(ruta.vehiculo_id)
            if not ruta.paradas:
                raise ErrorConfiguracion(f"La ruta de {ruta.vehiculo_id} no tiene paradas.")
            origen_esperado = ORIGEN_RUTA
            for parada in ruta.paradas:
                if parada.origen_id != origen_esperado:
                    raise ErrorConfiguracion(
                        f"{ruta.vehiculo_id}: la parada {parada.cliente_id} debería salir de "
                        f"«{origen_esperado}» y sale de «{parada.origen_id}».")
                if not (_es_entero(parada.viaje_min_minutos) and _es_entero(parada.viaje_max_minutos)):
                    raise ErrorConfiguracion(f"{ruta.vehiculo_id}/{parada.cliente_id}: el viaje debe ser entero.")
                if parada.viaje_min_minutos < 0 or parada.viaje_min_minutos > parada.viaje_max_minutos:
                    raise ErrorConfiguracion(
                        f"{ruta.vehiculo_id}/{parada.cliente_id}: el viaje debe cumplir 0 ≤ mínimo ≤ máximo.")
                origen_esperado = parada.cliente_id
        return self

    def a_dict(self) -> dict:
        """Solo tipos básicos: es lo que viaja a los trabajadores (spawn) en Process(args=...)."""
        datos = {clave: getattr(self, clave) for clave in CLAVES_ENTERAS + CLAVES_REALES}
        datos["hora_salida"] = _minutos_a_hora(self.hora_salida_min)
        datos["hora_limite"] = _minutos_a_hora(self.hora_limite_min)
        datos["rutas"] = [
            {"vehiculo_id": ruta.vehiculo_id,
             "paradas": [{"cliente_id": p.cliente_id, "origen_id": p.origen_id,
                          "viaje_min_minutos": p.viaje_min_minutos,
                          "viaje_max_minutos": p.viaje_max_minutos} for p in ruta.paradas]}
            for ruta in self.rutas
        ]
        return datos

    @staticmethod
    def desde_dict(datos: dict) -> "ConfiguracionCaso":
        if not isinstance(datos, dict):
            raise ErrorConfiguracion("El caso debe ser un objeto JSON.")
        faltan = [c for c in CLAVES_ENTERAS + CLAVES_REALES + ("hora_salida", "hora_limite", "rutas")
                  if c not in datos]
        if faltan:
            raise ErrorConfiguracion("Faltan claves en el caso: " + ", ".join(faltan) + ".")
        if not isinstance(datos["rutas"], list):
            raise ErrorConfiguracion("«rutas» debe ser una lista.")
        rutas = []
        for i, ruta in enumerate(datos["rutas"]):
            try:
                paradas = tuple(
                    Parada(str(p["cliente_id"]), str(p["origen_id"]),
                           p["viaje_min_minutos"], p["viaje_max_minutos"])
                    for p in ruta["paradas"])
                rutas.append(Ruta(str(ruta["vehiculo_id"]), paradas))
            except (KeyError, TypeError) as error:
                raise ErrorConfiguracion(f"La ruta {i + 1} está mal formada (falta {error}).") from None
        return ConfiguracionCaso(
            hora_salida_min=_hora_a_minutos(datos["hora_salida"], "hora_salida"),
            hora_limite_min=_hora_a_minutos(datos["hora_limite"], "hora_limite"),
            rutas=tuple(rutas),
            **{clave: datos[clave] for clave in CLAVES_ENTERAS + CLAVES_REALES},
        ).validar()


def cargar_caso(ruta: str) -> ConfiguracionCaso:
    """Lee el JSON del caso; toda falla sale como ErrorConfiguracion con un mensaje legible."""
    try:
        with open(ruta, encoding="utf-8") as archivo:
            datos = json.load(archivo)
    except FileNotFoundError:
        raise ErrorConfiguracion(f"No existe el archivo del caso: {ruta}") from None
    except json.JSONDecodeError as error:
        raise ErrorConfiguracion(f"El archivo del caso no es JSON válido (línea {error.lineno}).") from None
    except UnicodeDecodeError:
        raise ErrorConfiguracion("El archivo del caso no está en UTF-8.") from None
    except OSError as error:
        raise ErrorConfiguracion(f"No se pudo leer el archivo del caso: {error}") from None
    config = ConfiguracionCaso.desde_dict(datos)
    for ruta_caso in config.rutas:
        if len(ruta_caso.paradas) != PARADAS_POR_VEHICULO:
            raise ErrorConfiguracion(
                f"La ruta de {ruta_caso.vehiculo_id} debe tener {PARADAS_POR_VEHICULO} paradas.")
    return config

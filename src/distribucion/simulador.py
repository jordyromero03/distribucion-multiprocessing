import random

from distribucion.configuracion import ConfiguracionCaso
from distribucion.resultados import ResultadoJornada


class SimuladorJornada:
    def __init__(self, config: ConfiguracionCaso) -> None:
        self.config = config

    def simular(self, id_dia: int) -> ResultadoJornada:
        """Una jornada completa con random.Random(semilla_base + id_dia); orden de sorteos fijo."""
        c = self.config
        azar = random.Random(c.semilla_base + id_dia)  # local: no depende de PID, trabajador ni lote
        puntuales: dict[str, int] = {}
        tardias: dict[str, int] = {}
        retraso_total = 0
        for ruta in c.rutas:
            reloj = c.hora_salida_min  # cada vehículo arranca a las 08:00
            a_tiempo = tarde = 0
            for parada in ruta.paradas:
                # los tres sorteos siempre y en este orden: si cambia, se rompe la equivalencia
                viaje = azar.randint(parada.viaje_min_minutos, parada.viaje_max_minutos)
                sorteo = azar.random()
                descarga = azar.randint(c.descarga_min_minutos, c.descarga_max_minutos)
                incidente = sorteo < c.probabilidad_incidente  # p = 0 nunca, p = 1 siempre
                reloj += viaje + (c.demora_incidente_minutos if incidente else 0) + descarga
                if reloj <= c.hora_limite_min:
                    a_tiempo += 1
                else:
                    tarde += 1
                    retraso_total += reloj - c.hora_limite_min
            puntuales[ruta.vehiculo_id] = a_tiempo
            tardias[ruta.vehiculo_id] = tarde
        total_tardias = sum(tardias.values())
        return ResultadoJornada(
            id_dia=id_dia,
            puntuales_por_vehiculo=puntuales,
            tardias_por_vehiculo=tardias,
            retraso_total_min=retraso_total,
            costo_usd=len(c.rutas) * c.costo_vehiculo_usd + c.penalizacion_entrega_tardia_usd * total_tardias,
            jornada_puntual=total_tardias == 0,
        )

# Validación

Cada prueba con entradas, pasos, esperado, obtenido y evidencia. Las pruebas automáticas (`pytest`) están en `tests/`;
su salida se guarda en `resultados/validacion.txt`. Las evidencias manuales (capturas) van en `resultados/validacion/` como `gui-1-inicial.png` a `gui-6-error-validacion.png`.

**Estado:** ✅ pasó · ❌ falló (se deja escrito, no se borra) · ⏳ pendiente

| # | Prueba | Entradas | Pasos | Esperado | Obtenido | Evidencia | Estado |
|---|---|---|---|---|---|---|---|
| V01 | Entrega exactamente a las 12:00 | 1 parada por vehículo, viaje y descarga fijos, p = 0, total 720 | `pytest tests/test_manual.py` | Puntual, retraso 0, costo 120 | Puntual, retraso 0, costo 120 (comprobado en test_manual) | `validacion.txt` | ✅ |
| V02 | Entrega a las 12:01 | Igual, total 721 | idem | Tardía, retraso 1, costo 135 | Tardía, retraso 1, costo 135 (comprobado) | `validacion.txt` | ✅ |
| V03 | El reloj de V2 arranca en 08:00 | Caso con V1 largo y V2 corto | idem | V2 no hereda el reloj de V1 | V2 arranca a las 08:00 sin heredar el reloj de V1 | `validacion.txt` | ✅ |
| V04 | Secuencial = multiproceso (1 trabajador) | Semilla 2026, 1 000 días, lote 100 | `pytest tests/test_equivalencia.py` | Enteros idénticos; promedios con tolerancia 1e-9 | Enteros idénticos y promedios dentro de 1e-9 | `validacion.txt` | ✅ |
| V05 | Secuencial = multiproceso (2 trabajadores) | Igual | idem | Idéntico | Idéntico con 2 trabajadores | `validacion.txt` | ✅ |
| V06 | Días no divisible por el lote | 23 días, lote 10 | `pytest tests/test_lotes.py` | 23 jornadas, 276 entregas, sin duplicados ni faltantes | 3 lotes, 23 jornadas, 276 entregas, rangos [(0, 23)] con 1, 2 y 4 trabajadores | `validacion.txt` | ✅ |
| V07 | Probabilidad 0 | p = 0 | `pytest tests/test_bordes.py` | Reloj = viajes + descargas; ningún incidente | Sin demora de incidente (igual en secuencial y multiproceso) | `validacion.txt` | ✅ |
| V08 | Probabilidad 1 | p = 1 | idem | +demora en cada una de las 6 paradas por vehículo | +demora en cada parada; 5 puntuales y 1 tardía con los datos de la prueba | `validacion.txt` | ✅ |
| V09 | Cancelación con trabajadores activos | 100 000 días, 2 trabajadores, cancelar al 30 % | GUI y `test_bordes` | Estado «cancelada», solo jornadas completas, sin procesos vivos | Estado «cancelada», solo jornadas completas, sin procesos vivos (por coordinador y por ejecutar_multiproceso) | `validacion/gui-5-cancelada.png` + `validacion.txt` | ✅ |
| V10 | Entrada inválida | JSON ausente o roto; días = 0; p = 1,5; trabajadores = −1 | GUI y `test_bordes` | Mensaje claro, no inicia | ErrorConfiguracion en JSON ausente, roto, sin rutas, no UTF-8 y parámetros inválidos; la GUI muestra el motivo y no inicia | `validacion/gui-6-error-validacion.png` + `validacion.txt` | ✅ |
| V11 | Cierre de la ventana en ejecución | Multiproceso corriendo | Cerrar la ventana | `active_children() == []`, sin zombis (`ps`) | Cerrar con trabajadores vivos deja active_children() vacío; en la ventana real, `ps` no encuentra a los trabajadores después del cierre | `validacion/ventana.txt` + `validacion.txt` | ✅ |
| V12 | Fallo de un trabajador | Error forzado en un lote | `test_bordes` | Estado «error» con PID y código de salida; sin reintentos | Estado «error» con diagnóstico para excepción, muerte sin aviso y salida sin cubrir días | `validacion.txt` | ✅ |
| V13 | La GUI no se congela | 100 000 días | Ejecutar cada modo mientras cambia el tamaño de la ventana y un latido se programa cada 10 ms | Responde mientras corre | Mayor espera entre latidos: 44 ms en secuencial y 17 ms en multiproceso | `validacion/ventana.txt` + `validacion.txt` | ✅ |
| V14 | Indicadores iguales entre modos | Las 18 corridas oficiales, con GUI | `python -m distribucion experimentos --gui` y `python scripts/graficas.py` (verifica antes de graficar) | Mismos indicadores por tamaño | 10 000: 98,68 % · 85,00 % · 0,149 min · 122,38 USD; 100 000: 98,67 % · 84,84 % · 0,151 min · 122,39 USD, idénticos en los 3 modos (también en las dos series sin GUI) | `mediciones.csv` | ✅ |
| V15 | Más lotes de los que admite una cola en macOS | 40 000 días, lote 1 | `pytest tests/test_lotes.py` | Termina sin bloquearse | El coordinador envía los lotes por tandas (máximo 10 000 en cola); antes `put()` se bloqueaba con más de 32 767 | `validacion.txt` | ✅ |
| V16 | Ctrl+C en la terminal | 3 000 000 días | `pytest tests/test_cli.py` | Muestra lo completado y no deja procesos | Estado «cancelada», código 130, grupo de procesos vacío | `validacion.txt` | ✅ |
| V17 | Recorrido de un usuario en la ventana | Todos los campos (válidos e inválidos), botones y estados | `pytest tests/test_usuario.py` | Nunca se bloquea ni deja procesos | Pasa; incluye 4 secuencias de 150 acciones al azar | `validacion.txt` | ✅ |
| V18 | Trabajador terminado desde fuera (`kill -9`) | 3 000 000 días, en 6 vueltas, cancelando a veces de inmediato | `pytest tests/test_bordes.py tests/test_usuario.py` | Avisa, no se congela y permite ejecutar de nuevo | Estado «error» con PID; el principal ya no espera el candado del `Event` que dejó tomado el proceso muerto | `validacion.txt` | ✅ |
| V19 | El sistema no deja crear todos los procesos | 4 trabajadores, falla el tercero (simulado) | idem | Avisa y el programa puede terminar | Mensaje claro, sin procesos vivos | `validacion.txt` | ✅ |
| V20 | Códigos de salida al cerrar | Trabajador que completa y sale con código 4 | `pytest tests/test_lotes.py` | No se informa como completa | Estado «error» con los códigos de salida | `validacion.txt` | ✅ |
| V21 | El progreso sigue al cálculo | 400 000 días, 2 trabajadores, sondeo cada 20 ms | `pytest tests/test_lotes.py` | La barra no se atrasa | El 80 % se consolida antes del 93 % del tiempo total (antes llegaba casi todo al final) | `validacion.txt` | ✅ |

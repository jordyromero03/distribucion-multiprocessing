# Validación

Misma idea que `pruebas/VALIDACION.md` de UPSGlam: cada prueba con entradas, pasos, esperado, obtenido y evidencia. Las pruebas automáticas (`pytest`) están en `tests/`;
su salida se guarda en `resultados/validacion.txt`. Las evidencias manuales (capturas) van en `resultados/validacion/` con el número de la prueba (`V08-cancelada.png`).

**Estado:** ✅ pasó · ❌ falló (se deja escrito, no se borra) · ⏳ pendiente

| # | Prueba | Entradas | Pasos | Esperado | Obtenido | Evidencia | Estado |
|---|---|---|---|---|---|---|---|
| V01 | Entrega exactamente a las 12:00 | 1 parada por vehículo, viaje y descarga fijos, p = 0, total 720 | `pytest tests/test_manual.py` | Puntual, retraso 0, costo 120 | | `validacion.txt` | ⏳ |
| V02 | Entrega a las 12:01 | Igual, total 721 | idem | Tardía, retraso 1, costo 135 | | `validacion.txt` | ⏳ |
| V03 | El reloj de V2 arranca en 08:00 | Caso con V1 largo y V2 corto | idem | V2 no hereda el reloj de V1 | | `validacion.txt` | ⏳ |
| V04 | Secuencial = multiproceso (1 trabajador) | Semilla 2026, 1 000 días, lote 100 | `pytest tests/test_equivalencia.py` | Enteros idénticos; promedios con tolerancia 1e-9 | | `validacion.txt` | ⏳ |
| V05 | Secuencial = multiproceso (2 trabajadores) | Igual | idem | Idéntico | | `validacion.txt` | ⏳ |
| V06 | Días no divisible por el lote | 23 días, lote 10 | `pytest tests/test_lotes.py` | 23 jornadas, 276 entregas, sin duplicados ni faltantes | | `validacion.txt` | ⏳ |
| V07 | Probabilidad 0 | p = 0 | `pytest tests/test_bordes.py` | Reloj = viajes + descargas; ningún incidente | | `validacion.txt` | ⏳ |
| V08 | Probabilidad 1 | p = 1 | idem | +demora en cada una de las 6 paradas por vehículo | | `validacion.txt` | ⏳ |
| V09 | Cancelación con trabajadores activos | 100 000 días, 2 trabajadores, cancelar al 30 % | GUI y `test_bordes` | Estado «cancelada», solo jornadas completas, sin procesos vivos | | Captura + `validacion.txt` | ⏳ |
| V10 | Entrada inválida | JSON ausente o roto; días = 0; p = 1,5; trabajadores = −1 | GUI y `test_bordes` | Mensaje claro, no inicia | | Capturas | ⏳ |
| V11 | Cierre de la ventana en ejecución | Multiproceso corriendo | Cerrar la ventana | `active_children() == []`, sin zombis (`ps`) | | `ps` antes y después | ⏳ |
| V12 | Fallo de un trabajador | Error forzado en un lote | `test_bordes` | Estado «error» con PID y código de salida; sin reintentos | | `validacion.txt` | ⏳ |
| V13 | La GUI no se congela | 100 000 días | Ejecutar y mover/redimensionar la ventana | Responde mientras corre | | Video corto o captura | ⏳ |
| V14 | Indicadores iguales entre modos | Las 18 corridas | Revisar `mediciones.csv` | Mismos indicadores por tamaño | | `mediciones.csv` | ⏳ |

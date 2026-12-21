# Plan de la Práctica 04 — Simulación de distribución urbana con multiprocessing

**Materia:** Computación Paralela (UPS) · **Docente:** Ing. Gabriel León Paredes, PhD · **Guía:** GUIA-PRL-001, práctica 04
**Equipo:** Michael Lata · Jordy Romero · Andrés Morocho · **Repo:** `jordyromero03/distribucion-multiprocessing` (privado por ahora)
**Cierre real: lunes 21 de diciembre de 2026, 14:00** (la meta interna fue el domingo 20, para ir rápido). La entrega es por grupo (Grupo H). Calendario detallado en §11.

> **Estado al 20/12:** los tres bloques están implementados y mergeados (o en revisión) y las 18 corridas oficiales son las de la GUI; este documento es el **plan original** y se conserva como historial. Las casillas sin marcar no reflejan el estado real: manda el repositorio y la guía.

> [!IMPORTANT]
> **Correcciones tras leer la guía original (20/12, Andrés).** (1) El cierre en el AVAC es el **lunes 21 de diciembre a las 14:00**; la entrega es por grupo (Grupo H).
> (2) La guía pide que la medición **corresponda a la aplicación con GUI** y documentar la frecuencia del progreso: las 18 corridas oficiales se hicieron con
> `python -m distribucion experimentos --gui` (`resultados/`); las series sin GUI quedan como referencia (`resultados/sin_gui/` y `resultados/sin_gui_m1/`).
> (3) La guía dice **no** determinar el fin con `Queue.empty()` o `qsize()`; el coordinador usa centinelas y mensajes `FIN`. (4) Hay que reportar los tres tiempos
> de cada modo, además de promedio, mínimo y máximo. (5) Dependencias con versión exacta. Donde este plan diga otra cosa, manda la guía.

> [!WARNING]
> La guía habla de parejas, pero la entrega del AVAC es por grupo (Grupo H); se trabajó como trío con el reparto de abajo.

Este documento sigue el método de la P02 (`convolucion-pycuda/PLAN.md`, escrito por Michael): **bloques con archivos propios, interfaz fija entre bloques
y una rama por bloque**. Esta vez el reparto lo hizo Jordy, y además se **equilibró por esfuerzo** porque somos tres integrantes (el único grupo así del curso; ver §10). Todo lo que pide la guía está en la matriz de la sección 1; nada queda fuera.

## Índice

1. [Qué pide la guía y dónde se cubre](#1-qué-pide-la-guía-y-dónde-se-cubre)
2. [Datos del caso](#2-datos-del-caso)
3. [Modelo y reglas de la simulación](#3-modelo-y-reglas-de-la-simulación)
4. [Diseño orientado a objetos](#4-diseño-orientado-a-objetos)
5. [Arquitectura multiproceso](#5-arquitectura-multiproceso)
6. [Interfaz gráfica](#6-interfaz-gráfica)
7. [Validación obligatoria](#7-validación-obligatoria)
8. [Experimentos y medición](#8-experimentos-y-medición)
9. [Informe: las 6 preguntas](#9-informe-las-6-preguntas)
10. [Reparto por bloques](#10-reparto-por-bloques)
11. [Cronograma sugerido](#11-cronograma-sugerido)
12. [Flujo de trabajo con git](#12-flujo-de-trabajo-con-git)
13. [Prohibido, riesgos y errores típicos](#13-prohibido-riesgos-y-errores-típicos)
14. [Lista final de entrega y autoevaluación con la rúbrica](#14-lista-final-de-entrega-y-autoevaluación-con-la-rúbrica)
15. [Por qué se decidió así (para la defensa)](#15-por-qué-se-decidió-así-para-la-defensa)
16. [Para la defensa (los tres, individual)](#16-para-la-defensa-los-tres-individual)

---

## 1. Qué pide la guía y dónde se cubre

Objetivos de la guía: (1) diseñar una aplicación orientada a objetos que estime cumplimiento y costo con Monte Carlo; (2) paralelismo por procesos en Python,
con lotes, comunicación y cancelación cooperativa; (3) verificar equivalencia con la referencia secuencial y analizar el rendimiento con experimentos reproducibles.

| Sección de la guía | Requisito | Dónde se cubre | Quién | Prueba / evidencia |
|---|---|---|---|---|
| Problema | Estimar % de entregas puntuales, frecuencia de jornadas completas puntuales, costo promedio diario y si se alcanza el 95 % de jornadas puntuales | §3, `Indicadores` | Michael | Indicadores en GUI e informe |
| 1 | Cargar el caso desde `caso_distribucion.json`; **no duplicar rutas ni costos** como constantes | `configuracion.cargar_caso` | Michael | `test_bordes` (JSON inválido) |
| 1 | La GUI solo cambia los parámetros indicados en la sección 6 (rutas/horarios/costos/rangos quedan en el JSON) | `ConfiguracionCaso.con` | Michael + Andrés | revisión de código |
| 2 | Un escenario independiente por día; semilla `semilla_base + id_dia` con `random.Random` local | `SimuladorJornada` | Michael | `test_equivalencia` |
| 2 | Orden de sorteos (viaje, incidente, descarga), reloj a las 08:00 por vehículo, puntual si ≤ 12:00, retraso `max(0, …)`, seguir la ruta aunque se pase | `SimuladorJornada.simular` | Michael | `test_manual` |
| 2 | Sin `sleep()`; la carga viene del cómputo | todo el código | todos | revisión |
| 3 | Diseño OO justificado, diagrama de clases coherente con el código, lógica reutilizable sin widgets | §4 | Michael (diseño y justificación), Andrés (diagrama final y coherencia con el código) | diagrama + informe |
| 4 | Secuencial en bloques cortos para no congelar la GUI (`after()`) | `EjecutorSecuencial.avanzar` | Michael | GUI |
| 4 | Multiproceso: `Process`, `Queue` de tareas, `Queue` de resultados, `Event`, centinelas y `join()` | §5 | Jordy | `test_bordes`, `test_lotes` |
| 4 | Contexto `spawn`, `if __name__ == "__main__":`, mensajes serializables, nada de objetos de la GUI | §5 | Jordy | revisión + `test_firmas` |
| 4 | Principal envía configuración e ids; trabajador simula local y devuelve acumuladores (no resultados por viaje/descarga) | §5 | Jordy | revisión |
| 4 | Consolidación en el principal: contar días, detectar duplicados/faltantes; el fin **no** se decide con `empty()`/`qsize()` (centinelas y `FIN`) | `CoordinadorMultiproceso.sondear` | Jordy | `test_lotes` |
| 4 | Consultar colas **mientras** los procesos trabajan; `join()` solo después de recibir los resultados | §5 | Jordy | `test_bordes` |
| 4 | Cancelar: detener despacho, activar evento, recuperar jornadas completas, estado «cancelada» con cantidad completada | §5 | Jordy | `test_bordes` |
| 4 | Errores por mensaje y salida inesperada por `exitcode`; sin reintentos | §5 | Jordy | `test_bordes` |
| 4 | Al cerrar la ventana: liberar procesos y colas ordenadamente, `terminate()` solo último recurso | §5 | Jordy | `test_bordes` (sin procesos vivos) |
| 4 | **No** `Pool`/`ProcessPoolExecutor`/librerías de paralelismo; **no** `Lock/Barrier/Semaphore`/memoria compartida; **no** `threading` en trabajadores | §13 | todos | revisión |
| 5 | Indicadores: entregas puntuales %, jornadas completamente puntuales %, retraso promedio por entrega, costo promedio diario, resultados por ruta (V1/V2), evaluación de la meta 95 % | `Indicadores` | Michael | tabla del informe |
| 5 | Mostrar escenarios solicitados y completados, modo, procesos, semilla, tiempo; «sin datos» si no hay días; **no** usar cancelados para concluir meta ni aceleración | GUI + `Indicadores` | Andrés + Michael | `test_bordes` |
| 6 | GUI con Tkinter/PyQt/PySide; entradas validadas (días, semilla, trabajadores, lote, probabilidad, demora) | §6 | Andrés | revisión + capturas |
| 6 | Controles (secuencial / multiproceso / cancelar), bloqueo anti-doble ejecución, progreso, resultados, comparación de tiempos, errores comprensibles | §6 | Andrés | capturas |
| 7 | 4 validaciones obligatorias (manual, equivalencia, 23 días/lote 10, bordes) | §7 | Michael / Jordy | `tests/` |
| 8 | 18 corridas (10 000 y 100 000 días × 3 modos × 3 repeticiones), semilla 2026, lote 100, p 0,10, demora 20 | §8 | Michael | `resultados/mediciones.csv` |
| 8 | `perf_counter`, qué entra y qué no en el tiempo, un equipo, registrar entorno, CSV con campos pedidos | §8 | Michael | CSV + `equipo.txt` |
| 8 | Ts, Tp (promedio y mín/máx), rendimiento = N/tiempo, `S = Ts/Tp`, `E = S/p`; no se exige S > 1 | §8 | Michael | tabla + gráfica |
| 9 | 6 preguntas de análisis | §9 | reparto en §9 | informe |
| 10 | Repo GitHub (código, JSON, dependencias, README, pruebas, CSV, capturas GUI, commit evaluado) | §14 | todos | repo |
| 10 | Informe PDF (integrantes, modelo, diagrama de clases, flujo de procesos y mensajes, entorno, validaciones, tabla y gráfica, análisis, conclusiones, aportes) | §14 | cada uno su capítulo; Andrés integra | PDF |
| 10 | AVAC: PDF + enlace al repo accesible; sin diapositivas ni exposición | §14 | Andrés (sube); los tres revisan | entrega |
| Material | Registrar versiones de Python y bibliotecas | `equipo.txt`, README | Michael (equipo), Andrés (README) | archivo |

## 2. Datos del caso

Distribuidora ficticia de alimentos en Cuenca. **2 vehículos, 6 restaurantes cada uno, 12 entregas por jornada.** Salen del depósito (`DEP`) a las **08:00** y todas las
descargas deben terminar a más tardar a las **12:00** (límite **inclusivo**). Los clientes y tiempos son didácticos, no reales.

| Parámetro | Valor (clave del JSON) |
|---|---|
| Salida / límite | `hora_salida` "08:00" · `hora_limite` "12:00" → minutos desde medianoche: **480** y **720** |
| Viaje por tramo | entero uniforme en `[viaje_min_minutos, viaje_max_minutos]` de **cada tramo** |
| Descarga | entero uniforme en `[10, 20]` (`descarga_min_minutos`, `descarga_max_minutos`) |
| Incidente | probabilidad `probabilidad_incidente` = 0,10 por tramo; si ocurre suma `demora_incidente_minutos` = 20 |
| Costo | `costo_vehiculo_usd` = 60 por vehículo y jornada; `penalizacion_entrega_tardia_usd` = 15 por entrega tardía |
| Meta | `meta_jornadas_puntuales` = 0,95 (95 % de las jornadas con las 12 entregas puntuales) |
| Configuración inicial | `dias` 10 000 · `semilla_base` 2026 · `trabajadores` 2 · `tamano_lote` 100 |

| Vehículo | Tramos (orden) | Viaje (min) |
|---|---|---|
| V1 | DEP→R01, R01→R02, R02→R03, R03→R04, R04→R05, R05→R06 | 15–25, 10–20, 15–25, 10–20, 15–25, 10–20 |
| V2 | DEP→R07, R07→R08, R08→R09, R09→R10, R10→R11, R11→R12 | 20–30, 15–25, 10–20, 15–25, 10–20, 15–25 |

Supuestos del modelo (se citan en el informe y en las conclusiones): todo cabe en el vehículo; sin reposición, descansos ni ventanas horarias individuales; **no hay retorno al
depósito**; la jornada termina al completar la sexta descarga. Costo diario = `2 × 60 + 15 × entregas_tardías` (siempre entero).

## 3. Modelo y reglas de la simulación

Una **jornada** (un «día simulado») es un escenario independiente que contiene los viajes, incidentes y descargas de ambos vehículos. **No** se genera un solo valor por día
ni se pregenera todo previamente: cada día se produce al simularlo.

```text
simular(id_dia):
    azar = random.Random(semilla_base + id_dia)         # local; no depende de PID, trabajador ni lote
    para vehiculo en [V1, V2]:                          # primero V1, luego V2
        reloj = hora_salida                             # 480; se reinicia por vehículo
        para parada en vehiculo.paradas (en orden del JSON):
            viaje    = azar.randint(parada.viaje_min, parada.viaje_max)
            sorteo   = azar.random()
            descarga = azar.randint(descarga_min, descarga_max)       # los 3 sorteos SIEMPRE, haya o no incidente
            incidente = sorteo < probabilidad_incidente                # con p = 0 nunca; con p = 1 siempre
            reloj += viaje + (demora_incidente si incidente) + descarga
            # reloj = hora de entrega completada
            si reloj <= hora_limite: puntual
            si no:                  tardía; retraso = reloj - hora_limite   (se sigue la ruta)
    costo = 2 × costo_vehiculo + penalizacion × tardías
    jornada_puntual = (puntuales == 12)
```

**Ejemplo de la guía:** sale 08:00, viaja 18 min sin incidente, descarga 12 min → primera entrega a las 08:30. La segunda parada parte de las 08:30. Cada vehículo
avanza por separado dentro de su jornada.

**Por qué el orden de sorteos es parte del contrato:** `Random.randint` y `Random.random` avanzan el mismo generador. Si el secuencial sortea (viaje, incidente, descarga) y el
trabajador (viaje, descarga, incidente), el mismo día da resultados distintos y la equivalencia se rompe aunque la semilla sea idéntica. Por eso los tres sorteos se
hacen siempre y siempre en el mismo orden (también cuando `p = 0` o `p = 1`).

**Todo en enteros:** minutos, retrasos y costos son enteros, así los acumuladores se suman **exactos** y el resultado no depende del orden en que lleguen los lotes. Solo
los promedios son decimales, y se comparan con tolerancia explícita.

### Indicadores (sección 5 de la guía)

| Indicador | Fórmula (con `D` días completados) |
|---|---|
| Entregas puntuales (%) | `100 × entregas_puntuales / (12 × D)` |
| Jornadas completamente puntuales (%) | `100 × días_con_12_puntuales / D` |
| Retraso promedio por entrega (min) | `suma de retrasos / (12 × D)` (las puntuales aportan 0) |
| Costo promedio diario (USD) | `suma de costos diarios / D` |
| Resultados por ruta | % de entregas puntuales y número de tardías de V1 y de V2 |
| Evaluación de la meta | ¿`jornadas_puntuales_pct` ≥ 95? Es una **estimación bajo los supuestos del modelo** |

Si `D = 0`: todos «sin datos» (sin dividir por cero). Si la ejecución fue cancelada, la meta **no** se evalúa con esos datos y la aceleración **no** se calcula.

### Lo que ya sé del caso (prueba rápida, 10 000 días, semilla 2026; reconfirmar con el código final)

- Entregas puntuales ≈ **98,7 %**; jornadas con las 12 puntuales ≈ **85,0 %** → **no llega al 95 %**. Es una conclusión importante para la pregunta 1.
- Hipótesis para explicarla (comprobar con datos de V1 vs V2): V2 tiene más tiempo de viaje (promedio 115 min vs 105) y menos holgura (≈ 23 min vs ≈ 33 con el incidente esperado), y basta
  **una** entrega tardía para que la jornada deje de ser «completa».
- Secuencial: 10 000 días ≈ 0,1 s; 100 000 ≈ 1 s. Con tan poco trabajo por día, el multiproceso con 10 000 días probablemente **no acelere** (S < 1) por el costo de crear procesos y
  pasar mensajes. No es un error: es la respuesta a la pregunta 4. La guía dice que no se exige S > 1.

## 4. Diseño orientado a objetos

Cada pareja decide las clases; se evalúan responsabilidades justificadas, separación de componentes, lógica reutilizable (sin widgets) y diagrama coherente con el código.

```mermaid
classDiagram
    class Parada { cliente_id; origen_id; viaje_min_minutos; viaje_max_minutos }
    class Ruta { vehiculo_id; paradas }
    class ConfiguracionCaso { hora_salida_min; hora_limite_min; descarga_*; probabilidad_incidente; demora; costos; meta; dias; semilla_base; trabajadores; tamano_lote; rutas; con(); validar(); a_dict(); desde_dict() }
    class SimuladorJornada { simular(id_dia) ResultadoJornada }
    class ResultadoJornada { id_dia; puntuales_por_vehiculo; tardias_por_vehiculo; retraso_total_min; costo_usd; jornada_puntual }
    class Acumulador { vacio(); agregar(); sumar(); a_dict(); desde_dict() }
    class Indicadores { desde(acumulador, config) }
    class EjecutorSecuencial { avanzar(max_dias) }
    class CoordinadorMultiproceso { iniciar(); sondear(); cancelar(); cerrar() }
    class EstadoEjecucion { estado; dias_completados; lotes_recibidos; pids; mensaje_error }
    class AplicacionDistribucion { ejecutar() }
    ConfiguracionCaso "1" o-- "2" Ruta
    Ruta "1" o-- "6" Parada
    SimuladorJornada --> ConfiguracionCaso
    SimuladorJornada ..> ResultadoJornada : produce
    Acumulador ..> ResultadoJornada : agrega
    Indicadores ..> Acumulador : resume
    EjecutorSecuencial --> SimuladorJornada
    EjecutorSecuencial --> Acumulador
    CoordinadorMultiproceso --> Acumulador
    CoordinadorMultiproceso ..> EstadoEjecucion : devuelve
    AplicacionDistribucion --> EjecutorSecuencial
    AplicacionDistribucion --> CoordinadorMultiproceso
    AplicacionDistribucion ..> Indicadores
```

| Clase | Responsabilidad única | No debe hacer |
|---|---|---|
| `ConfiguracionCaso` (+ `Parada`, `Ruta`) | Datos del caso leídos del JSON; validación; copia inmutable con `con()` | Simular, medir, dibujar |
| `SimuladorJornada` | Reglas de **una** jornada con su semilla; devuelve un resultado | Saber de procesos, lotes, GUI o tiempos |
| `ResultadoJornada` | Valor inmutable de una jornada | Acumular |
| `Acumulador` | Sumar resultados y otros acumuladores; serializar a `dict`; recordar rangos de días cubiertos | Calcular porcentajes |
| `Indicadores` | Convertir un acumulador en los indicadores de negocio (con «sin datos») | Simular |
| `EjecutorSecuencial` | Referencia de corrección y rendimiento; avanza por bloques cortos | Crear procesos |
| `CoordinadorMultiproceso` + `trabajar` | Procesos, colas, evento, consolidación, cancelación, cierre | Conocer widgets |
| `AplicacionDistribucion` | Entradas, validación visual, botones, progreso (solo en el proceso principal) | Simular |

**Alternativa considerada y descartada (pregunta 6):** *un `Vehiculo` con su propio `Random`*, o una sola clase `Simulacion` que mezcle cálculo y GUI. Se descarta porque cada vehículo
con su generador deja de ser reproducible por día (el resultado dependería del orden en que se creen), y mezclar GUI y lógica impide reutilizar la lógica en los trabajadores
(no se puede serializar una ventana a otro proceso).

**Regla del código** (preferencia de Jordy): nombres del dominio en español, funciones cortas, comentarios de una línea solo para el porqué, nada genérico.

## 5. Arquitectura multiproceso

### Reparto del trabajo

Se paraleliza **por jornada** (los días son independientes y cada uno usa su propia semilla), agrupadas en **lotes** de `tamano_lote` días consecutivos. El último lote puede traer
menos días (p. ej. 23 días con lote 10 → lotes de 10, 10 y 3). No se paraleliza por vehículo (solo 2, desbalanceado y sin escala) ni por viaje (grano demasiado fino).

### Procesos y colas

```mermaid
sequenceDiagram
    participant P as Principal (GUI / CLI)
    participant T as cola_tareas
    participant W as Trabajador k
    participant R as cola_resultados
    P->>P: parte [0, N) en lotes
    P->>W: crea procesos (spawn) con config_dict, colas y evento
    P->>T: (LOTE, id, ini, fin) × L  y  None × trabajadores
    loop mientras haya tarea
        W->>T: get()
        W->>W: simula día a día (consulta evento antes de cada día) y acumula LOCAL
        W->>R: (RESULTADO, id, pid, ini, dias_hechos, acumulador)
    end
    W->>R: (FIN, pid)
    P->>R: sondear(): get_nowait() sin bloquear la GUI
    P->>P: consolida, verifica rangos y cuenta lotes
    P->>W: join(timeout) SOLO tras recibir todos los FIN
```

**Elementos obligatorios de la guía → dónde están:** `multiprocessing.Process` (un proceso por trabajador, con PID visible) · `Queue` de tareas · `Queue` de resultados ·
`multiprocessing.Event` para cancelar · centinelas `None` y `join()` para el cierre normal.

### Protocolo de mensajes (todo serializable: tuplas, `dict`, enteros, cadenas)

| Cola | Mensaje | Contenido |
|---|---|---|
| tareas | lote | `("LOTE", lote_id, dia_inicio, dia_fin_exclusivo)` |
| tareas | centinela | `None` (uno por trabajador) |
| resultados | parcial/total de un lote | `("RESULTADO", lote_id, pid, dia_inicio, dias_hechos, acumulador_dict)` |
| resultados | error | `("ERROR", pid, lote_id, texto)` |
| resultados | fin | `("FIN", pid)` |

La configuración viaja **una vez** como `dict` en `Process(args=...)`; el trabajador reconstruye su `SimuladorJornada`. **Nunca** se envía nada de la GUI ni resultados por viaje o descarga:
el trabajador acumula local y devuelve **un** acumulador por lote (menos mensajes, menos serialización).

### Máquina de estados del coordinador

```text
(nuevo) --iniciar()--> ejecutando --todos los lotes recibidos + todos los FIN--> completada
ejecutando --cancelar()--> ejecutando (evento activo) --todos los FIN--> cancelada
ejecutando --mensaje ERROR / proceso muerto sin FIN--> error
```

### Decisiones que hay que saber defender

- **`spawn` explícito** (`multiprocessing.get_context("spawn")`): el comportamiento es igual en Linux, macOS y Windows (en Python 3.14 el predeterminado de Linux ya no es `fork`).
  Obliga a: función de trabajador a nivel de módulo, argumentos serializables y `if __name__ == "__main__":`.
- **Acumular local y devolver por lote:** reduce mensajes y mantiene el principal libre para la GUI.
- **`sondear()` no bloquea:** usa `get_nowait()` en un ciclo corto; la GUI lo invoca con `after(100, …)`. Sin esto la ventana se congela.
- **Orden de cierre:** primero recibir **todos** los resultados y `FIN`, después `join()`. Un `join()` con datos aún en la cola puede **bloquearse para siempre**.
- **Cancelación cooperativa:** el trabajador consulta `evento.is_set()` **antes de cada jornada**; al verlo, entrega **lo que sí completó** del lote en curso (`dias_hechos < tamaño`),
  no toma más lotes y manda `FIN`. El principal consolida solo jornadas completas y muestra «cancelada» con la cantidad completada. Tras cancelar, el principal **vacía `cola_tareas`**
  (los lotes sin despachar) antes de cerrar, para que no se cuelgue el hilo interno de la cola.
- **Errores:** excepción en el trabajador → mensaje `ERROR` con PID y lote, y sale con código ≠ 0. Si un proceso muere sin avisar, `sondear()` lo detecta con `is_alive()`/`exitcode`
  y pasa a `error` informando PID y código. **No** se reintentan tareas.
- **Consolidación:** cada resultado trae `(dia_inicio, dias_hechos)`; el principal verifica que los rangos **no se solapen** (duplicados) y que, en `completada`, **cubran `[0, N)`
  sin huecos** (faltantes). En `cancelada` puede haber huecos (lotes que nunca empezaron) pero nunca solapes.
- **Fin normal:** `lotes_recibidos == lotes_totales` **y** un `FIN` por trabajador. `Queue.empty()`/`qsize()` solo se usan como apoyo (no son fiables como única señal).
- **Cierre de la ventana:** cancelar → drenar → `join(timeout)` → `terminate()` solo si algún proceso no sale. Al terminar, `multiprocessing.active_children() == []`.
- **Hilos internos de `Queue`:** `multiprocessing.Queue` usa un hilo interno de alimentación; la guía acepta que una biblioteca los use. Lo que **no** vale es implementar los trabajadores con `threading`.
- **Más trabajadores que lotes:** válido; los sobrantes reciben su centinela, mandan `FIN` y salen.

## 6. Interfaz gráfica

Tkinter (viene con Python; 8.6 en el equipo de Jordy). La GUI vive **solo en el proceso principal**; los trabajadores nunca la tocan. Estética sencilla: se evalúa funcionamiento y claridad.

| Zona | Contenido |
|---|---|
| Entradas | días (entero ≥ 1), semilla (entero ≥ 0), trabajadores (entero ≥ 1; **no aplica** en secuencial → deshabilitado), lote (entero ≥ 1), probabilidad de incidente (0 a 1), demora por incidente (entero ≥ 0 min) |
| Controles | «Ejecutar secuencial», «Ejecutar multiproceso», «Cancelar»; **no se puede iniciar una segunda ejecución** ni cambiar parámetros mientras corre |
| Seguimiento | barra/porcentaje por **días completados**, estado (listo / ejecutando / completada / cancelada / error), modo y trabajadores; consulta por `after(100, …)` + `sondear()` (sin bloquear el bucle gráfico) |
| Resultados | indicadores de la sección 5, escenarios solicitados vs completados, modo, procesos (PIDs), semilla, tiempo |
| Comparación | tabla con **al menos** el último secuencial y el último multiproceso con su tiempo (solo de ejecuciones **equivalentes** y completas) |
| Errores | mensaje comprensible: archivo ausente, JSON inválido o con estructura errónea, valores inválidos, fallo de trabajador |

- Rutas, horarios, costos y rangos de viaje/descarga **no se editan** en la GUI: viven en el JSON.
- Mapa, editor de rutas o animación de vehículos: **opcional**, no se hace.
- `protocol("WM_DELETE_WINDOW", …)`: cancela, vacía, hace `join` y cierra ordenadamente.
- Capturas para el repo y el informe: estado inicial, ejecución en curso, resultado secuencial, resultado multiproceso con comparación, cancelada, y un error de validación.

## 7. Validación obligatoria

| # | Requisito de la guía | Prueba | Cómo se controla | Quién |
|---|---|---|---|---|
| 1 | Ruta pequeña a mano con una entrega a las 12:00 y otra posterior; verificar reloj, retraso y penalización; documentar cómo se controlaron los valores | `tests/test_manual.py` | Configuración con 1 parada por vehículo, `viaje_min = viaje_max`, `descarga_min = descarga_max`, `p = 0`: 08:00 + viaje + descarga = **720** (puntual, retraso 0) y **721** (retraso 1, costo +15) | Michael |
| 2 | Misma semilla y configuración: secuencial = multiproceso con 1 y con 2 trabajadores; conteos y acumuladores **idénticos**; promedios con tolerancia explícita | `tests/test_equivalencia.py` | Campos enteros `==`; promedios `abs(a-b) <= 1e-9` | Michael (secuencial), Jordy (multiproceso) |
| 3 | Días no divisible por el lote: 23 días, lotes de 10 → 23 jornadas, 276 entregas, sin duplicados ni faltantes | `tests/test_lotes.py` | `dividir_en_lotes(23, 10) == [(0,0,10),(1,10,20),(2,20,23)]`; rangos cubren 0..22 exactamente una vez | Jordy |
| 4 | p = 0 y 1; cancelación con trabajadores activos; entrada inválida; cierre sin procesos vivos | `tests/test_bordes.py` | p=0 → solo viaje+descarga; p=1 → +demora en cada parada; cancelar a mitad → «cancelada» con jornadas completas; JSON/parámetros inválidos → `ErrorConfiguracion`; `active_children() == []` | Jordy |
| — | Interfaz congelada | `tests/test_firmas.py` (ya pasa) | compara nombres de parámetros de cada función pública | todos |

Se entregan como pruebas automatizadas (`pytest`) con resultados documentados en el informe. Hoy: **21 pasan** (firmas) y **14 están marcadas como pendientes** (se quitan los `skip` al implementar).

## 8. Experimentos y medición

**18 ejecuciones completas** (parámetros fijos: semilla 2026, lote 100, p 0,10, demora 20 min, JSON original; el lote **no** es factor, aunque es configurable).

| Días | Modos | Repeticiones por modo |
|---|---|---|
| 10 000 | secuencial · multiproceso 1 trabajador · multiproceso 2 trabajadores | 3 |
| 100 000 | secuencial · multiproceso 1 trabajador · multiproceso 2 trabajadores | 3 |

**Qué entra en el tiempo (`time.perf_counter()`):** desde *antes* de preparar/despachar los lotes y crear los trabajadores hasta *después* de recibir y consolidar todos los resultados y cerrar
procesos y colas. En secuencial: preparación + cálculo + consolidación equivalentes.
**Qué no entra:** leer el JSON, exportar CSV, hacer gráficas, la presentación final. Las actualizaciones de progreso de la GUI deben ser moderadas con el mismo criterio; lo más limpio es
medir sin GUI desde `python -m distribucion experimentos` y **documentar** que la medición corresponde a la aplicación sin GUI.

**Protocolo:** una configuración a la vez, en el **mismo equipo**, sin otras cargas pesadas (cerrar navegadores; `ollama stop faro:latest` / `systemctl --user stop ollama.service` si
la GPU/CPU se usa), laptop enchufada y en modo de alto rendimiento. Registrar: SO, CPU (núcleos **físicos y lógicos**), RAM, versiones de Python y de Tk, método de inicio (`spawn`) → `resultados/equipo.txt`.

**CSV (`resultados/mediciones.csv`, 18 filas):** `tamano, modo, trabajadores, lote, semilla, probabilidad, demora, repeticion, dias_completados, segundos, estado` + `entregas_puntuales_pct,
jornadas_puntuales_pct, retraso_promedio_min, costo_promedio_usd` + `commit` (hash del código medido). Los indicadores deben ser **iguales** entre modos del mismo tamaño: sirven de comprobación de equivalencia.

**Métricas reportadas por tamaño:** los tres tiempos (promedio y mín/máx de las 3 repeticiones por modo), **rendimiento = N / tiempo**, **aceleración `S = Ts / Tp`**, **eficiencia `E = S / p`**,
donde `p` = trabajadores y `Ts`, `Tp` son los promedios secuencial y paralelo **con el mismo N**. Con 1 trabajador, `S` mide solo el costo de usar procesos (se espera S ≤ 1). **No se exige S > 1.**

## 9. Informe: las 6 preguntas

| # | Pregunta de la guía | Qué responder (pistas) | Datos de | Redacta |
|---|---|---|---|---|
| 1 | ¿Se alcanza el 95 %? ¿qué ruta concentra incumplimientos? ¿limitaciones? | Dar el % de jornadas puntuales (hoy ≈ 85 % en la prueba), comparar V1 vs V2 (tardías por ruta), decir que es una estimación bajo supuestos (sin tráfico real, sin ventanas por cliente, distribuciones uniformes, sin reposición) | Michael | Michael |
| 2 | ¿Por qué los escenarios son adecuados para paralelizar? Vehículo, jornada, lote, proceso | Los días son independientes (semilla propia, nada compartido); la jornada es la unidad natural; el lote controla el costo de comunicación; por vehículo no escala (2) | Michael y Jordy | Michael |
| 3 | ¿Mismos resultados? semillas, orden de generación, evidencia | `semilla_base + id_dia`, orden fijo de sorteos, acumuladores enteros, tablas de equivalencia de la prueba 2 y del CSV | Michael | Michael |
| 4 | ¿Cómo cambian tiempo, rendimiento, S y E al variar N y trabajadores? Creación de procesos, serialización, colas, consolidación, GUI | Costo fijo de crear procesos (`spawn`) frente al trabajo útil; con 10 000 días casi no compensa, con 100 000 sí; Ley de Amdahl simple; E < 1 por sobrecarga | Michael (CSV) | Michael (S y E con N y trabajadores) + Jordy (colas, serialización, creación de procesos) |
| 5 | ¿Cómo se resuelven cancelación, errores y cierre? ¿qué decisiones evitan bloqueos y resultados incompletos? | Evento cooperativo, jornadas completas, `get_nowait`, drenar antes de `join`, `exitcode`, `terminate` último recurso | Jordy | Jordy |
| 6 | ¿Qué responsabilidades se asignaron y por qué? alternativa considerada | §4 | Michael | Michael |

## 10. Reparto por bloques (igualitario entre los tres)

Somos el único grupo de tres; la guía está pensada para parejas. Para que sea justo se repartió por **esfuerzo estimado**, no solo por el peso de la rúbrica, y se cuidó que **cada uno** tenga:
(a) código propio con su prueba, (b) un capítulo propio del informe, (c) revisión del trabajo de otro, (d) commits visibles en el repo y (e) algo que poder explicar completo si el docente pregunta.

| Bloque | Responsable | Rama | Rúbrica que cubre | Esfuerzo estimado* |
|---|---|---|---|---|
| 1. Modelo + secuencial + **experimentos** | Michael Lata | `bloque-1-modelo` | Simulación 20 % + Experimentos 20 % = **40 %** | ≈ 14 h · mínimo vie 22:00 · código sáb 13:00 · mediciones sáb 23:00 |
| 2. Multiproceso | Jordy Romero | `bloque-2-multiproceso` | Multiprocessing **35 %** | ≈ 14 h · completo sáb 13:00 |
| 3. GUI + README/reproducibilidad + integración del informe | Andrés Morocho | `bloque-3-gui-reproducibilidad` | GUI 15 % + Diseño y reproducibilidad 10 % = **25 %** + integración | ≈ 14 h · GUI integrada sáb 18:00 · PDF dom 17:00 |

\* Estimación a priori (hipótesis, se ajusta con lo real): Michael 8 h modelo y pruebas + 4 h experimentos/gráficas + 2 h capítulo; Jordy 10 h multiproceso + 2 h pruebas 3 y 4 + 2 h capítulo;
Andrés 7 h GUI + 2 h README/capturas + 3 h integrar el informe + 2 h capítulo. La rúbrica pesa más el multiproceso (35 %), pero también es lo más difícil, por eso Jordy no recibe más tareas.
Michael queda con 40 % porque su bloque 1 es el más corto y de él salen las mediciones; Andrés tiene 25 % más la integración y entrega final.

**Informe en capítulos, cada uno escribe el suyo** (Andrés solo integra en una plantilla común, no redacta el de los demás):

| Capítulo del informe | Autor |
|---|---|
| Modelo, reglas, indicadores, validaciones 1–3, diagrama de clases (texto) y preguntas 1, 2, 3, 6 | Michael |
| Experimentos: entorno, tabla y gráfica, métricas y pregunta 4 (con datos) | Michael |
| Flujo de procesos y mensajes, cancelación/errores/cierre, validación 4 y pregunta 5, aporte a la 4 | Jordy |
| Interfaz gráfica (capturas), reproducibilidad (instalación, ejecución, pruebas), diagrama de clases final, conclusiones y recomendaciones, integrantes y contribuciones | Andrés |

**Revisión cruzada en anillo** (cada PR lo revisa alguien que no lo escribió, y así los tres conocen todo el código):
Michael revisa a Andrés → Andrés revisa a Jordy → Jordy revisa a Michael.

**Para poder explicar todo:** tras integrar, cada uno recorre una vez el código de los otros dos y escribe 5 preguntas de defensa sobre su propio bloque (a modo de simulacro entre ustedes).

**Dependencias:** el bloque 2 necesita `SimuladorJornada` y `Acumulador`; el 3 necesita `ejecutar_secuencial` y `CoordinadorMultiproceso`; las mediciones de Michael necesitan `ejecutar_multiproceso`. Michael entrega
**primero** `SimuladorJornada` y `Acumulador` (aunque sea mínimo). Mientras tanto Jordy y Andrés programan contra las firmas congeladas con un simulador falso (`día → Acumulador` constante), y
Michael, al terminar su modelo, deja lista la parte de experimentos que no depende del multiproceso (arnés, `equipo.txt`, gráficas con un CSV de prueba).

### Bloque 1 — Michael Lata
Archivos: `configuracion.py`, `modelo.py`, `simulador.py`, `resultados.py`, `secuencial.py`, `experimentos.py`, `scripts/info_equipo.sh`, `scripts/graficas.py`, `resultados/`, `tests/test_manual.py`, parte secuencial de `test_equivalencia.py`.

- [ ] `cargar_caso(ruta)`: leer el JSON, convertir `hora_salida`/`hora_limite` a minutos y validar claves, tipos y rangos (`min ≤ max`, `0 ≤ p ≤ 1`, 6 paradas por vehículo, `origen_id` encadenado) → `ErrorConfiguracion` con mensaje claro.
- [ ] `ConfiguracionCaso.validar/con/a_dict/desde_dict` (inmutable; `con()` devuelve copia).
- [ ] `SimuladorJornada.simular` exactamente como el pseudocódigo de §3.
- [ ] `ResultadoJornada`, `Acumulador` (entero, `sumar`, `a_dict`/`desde_dict`, rangos) e `Indicadores.desde` con «sin datos» y meta solo con días completados.
- [ ] `EjecutorSecuencial.avanzar(max_dias)` y `ejecutar_secuencial(config, cancelar)`.
- [ ] **Entregar primero** `SimuladorJornada` y `Acumulador` (aviso a Jordy y Andrés).
- [ ] Pruebas 1 y 3 (modelo) y parte secuencial de la 2; quitar los `skip` correspondientes.
- [ ] `experimentos.py`: 18 corridas, `perf_counter`, CSV con `COLUMNAS_CSV`, `resultados/equipo.txt`, `scripts/graficas.py` (tiempo, S, E); registrar el `commit` medido.
- [ ] Mediciones finales en **un solo equipo** (el de Michael, o el de más núcleos físicos); protocolo del §8.
- [ ] Capítulos del informe indicados arriba.
- **Hecho cuando:** `pytest` pasa sus pruebas, un día simulado a mano coincide con el código, el CSV tiene 18 filas con indicadores iguales entre modos del mismo tamaño y las gráficas se generan solas desde el CSV.

### Bloque 2 — Jordy Romero
Archivos: `multiproceso/mensajes.py`, `trabajador.py`, `coordinador.py`, `tests/test_lotes.py`, `test_bordes.py`, parte multiproceso de `test_equivalencia.py`.

- [ ] `dividir_en_lotes(dias, tamano_lote)` (último lote más corto).
- [ ] `trabajar(...)`: lotes hasta el centinela, evento antes de cada jornada, acumulación local, un `RESULTADO` por lote (parcial si se canceló), `ERROR` con PID y `FIN`.
- [ ] `CoordinadorMultiproceso`: `iniciar` (contexto `spawn`, colas, evento, procesos, lotes + centinelas), `sondear` (sin bloquear, consolidación, verificación de rangos, detección de procesos caídos), `cancelar`, `cerrar` (drenar, `join(timeout)`, `terminate` último recurso) y `pids` visibles.
- [ ] `ejecutar_multiproceso(config, cancelar)`: ciclo sobre `sondear()` con espera corta; si `cancelar` está activo, llama a `coordinador.cancelar()`.
- [ ] Pruebas 2 (multiproceso), 3 y 4; comprobar `active_children() == []`.
- [ ] Capítulo del informe indicado arriba.
- **Hecho cuando:** equivalencia exacta con el secuencial, cancelación y cierre sin procesos vivos y `S` medible con 100 000 días.

### Bloque 3 — Andrés Morocho
Archivos: `gui/app.py`, `__main__.py`, `README.md`, `requirements.txt`, `informe/` (plantilla y ensamblaje), capturas, AVAC.

- [ ] GUI Tkinter según §6 (entradas validadas, controles, bloqueo, progreso con `after`, resultados, comparación, errores, cierre de ventana). Empieza con el simulador/coordinador falsos y integra cuando existan los reales.
- [ ] CLI (`__main__.py`): `secuencial`, `multiproceso`, `gui` y, usando la función de Michael, `experimentos`.
- [ ] README completo: instalación, ejecución desde terminal, pruebas, repetición de experimentos y **versión de Python acordada** y versiones de bibliotecas.
- [ ] Plantilla LaTeX del informe (`informe/informe.tex`, un archivo por capítulo) desde el día 1, para que cada uno escriba en su capítulo sin conflictos de git.
- [ ] Capturas de la GUI (estado inicial, en curso, secuencial, multiproceso con comparación, cancelada, error de validación).
- [ ] Diagrama de clases final coherente con el código real; conclusiones, recomendaciones y tabla de contribuciones.
- [ ] Guardar la salida documentada de las pruebas (`pytest -v` → `resultados/validacion.txt`), requerida como evidencia de la sección 7.
- [ ] Armar el PDF, la etiqueta `entrega` con su hash y la AVAC.
- **Hecho cuando:** una persona nueva clona el repo y, siguiendo solo el README, corre la GUI, las pruebas y los experimentos.

## 11. Cronograma (cierre: domingo 20 de diciembre, 22:00)

Hoy es viernes 18 por la tarde: quedan unas **52 horas** hasta el cierre, de las que se puede trabajar con calma en unas 25 h. Por eso mandan las dependencias: **Michael desbloquea a los demás esta noche**.

| Cuándo | Michael | Jordy | Andrés |
|---|---|---|---|
| **Vie 18, tarde–noche** (hasta 22:00) | `cargar_caso`, `ConfiguracionCaso`, `SimuladorJornada` y `Acumulador` **mínimos** → PR 1 mergeado a `main` | `dividir_en_lotes`, `trabajador` y `coordinador` programados contra un simulador falso | Plantilla del informe; GUI (ventana, entradas validadas y botones) con ejecutores falsos |
| **Sáb 19, mañana** (hasta 13:00) | Bloque 1 completo: `Indicadores`, `EjecutorSecuencial`, pruebas 1 y 3, parte secuencial de la 2 | Coordinador completo (cancelar, cerrar, errores); pruebas 2, 3 y 4 con el simulador real | GUI: progreso con `after`, resultados, comparación, errores, cierre de ventana |
| **Sáb 19, 13:00** | **Punto de integración 1:** bloques 1 y 2 en `main` y `pytest` verde | | |
| **Sáb 19, tarde** (hasta 18:00) | Arnés de experimentos y `equipo.txt`; gráficas con CSV de prueba; revisa el PR de Andrés | Revisa el PR de Michael; empieza su capítulo | GUI integrada con los ejecutores reales; capturas; README; revisa el PR de Jordy |
| **Sáb 19, 18:00** | **Congelar el código** (solo correcciones) | | |
| **Sáb 19, noche** (hasta 23:00) | Corre las **18 corridas** (protocolo del §8) y sube CSV, `equipo.txt` y gráficas | Prueba cancelación y cierre a mano con la GUI | Genera `resultados/validacion.txt` |
| **Dom 20, mañana** (hasta 14:00) | Escribe sus capítulos (modelo, experimentos) | Escribe su capítulo (procesos y mensajes) | Escribe su capítulo y prepara el ensamblaje del PDF |
| **Dom 20, 14:00–17:00** | Revisa el informe completo | Revisa el informe completo | Integra capítulos, diagrama final, conclusiones y contribuciones |
| **Dom 20, 17:00–19:00** | Revisión final: clonar en limpio, seguir el README, `pytest`, GUI; simulacro de defensa | idem | idem |
| **Dom 20, 19:00–20:00** | Etiqueta `entrega`, hash en el informe, repo **accesible para el docente** | | **Sube la AVAC** (PDF + enlace) |
| **Dom 20, 20:00–22:00** | **Colchón.** Solo correcciones de último minuto | | |

**Puntos de control (si uno falla, se avisa al grupo en ese momento):** vie 22:00 `SimuladorJornada` y `Acumulador` en `main` · sáb 13:00 integración 1 · sáb 18:00 congelar código · sáb 23:00 CSV de 18 filas · dom 14:00 capítulos escritos · dom 20:00 entregado.

### Plan de recorte si vamos tarde (en este orden)

Lo que **no se recorta nunca** (es lo que la rúbrica pesa): simulación correcta, multiproceso con cancelación y cierre, las 4 validaciones, las 18 corridas con CSV y el informe con las 6 preguntas.

1. La tabla de comparación de la GUI se reduce a «último secuencial y último multiproceso», sin decoraciones.
2. Las gráficas pasan de 3 a 1 (tiempos); S y E quedan solo en tabla.
3. Las capturas se reducen a: en curso, resultado con comparación, cancelada y un error.
4. El simulacro de defensa se hace en 30 minutos.
5. La GUI no recibe mejoras estéticas (la guía dice que puede ser sencilla).

### Cosas que hay que resolver **hoy** (si no, bloquean todo)

- [ ] Invitar a Michael y Andrés como colaboradores del repo (lo hace Jordy; faltan sus usuarios de GitHub).
- [ ] Acordar la **versión de Python** de los tres (p. ej. 3.12) y escribirla en el README; sin eso, la misma semilla podría dar otros resultados.
- [ ] Michael y Andrés leen `PLAN.md` (§3 a §6 y su bloque) y confirman el reparto.
- [ ] Preguntar al ing. León si el trío entrega una sola AVAC y si el repo puede quedar privado con invitación.
- [ ] Todos confirman que `tkinter` funciona (`python -m tkinter`).

## 12. Flujo de trabajo con git

1. `git clone` y una rama por bloque (`bloque-1-modelo`, `bloque-2-multiproceso`, `bloque-3-gui-reproducibilidad`).
2. Antes del Pull Request hacia `main`: `pytest` pasa y `python -m distribucion …` corre. No cambiar firmas sin avisar al grupo (`test_firmas.py` lo detecta).
3. Commits convencionales (`feat:`, `fix:`, `test:`, `docs:`) **sin** `Co-Authored-By` ni menciones a Claude: solo los nombres de ustedes.
4. Revisión cruzada **en anillo**: Michael revisa a Andrés, Andrés a Jordy, Jordy a Michael. Nadie mergea su propio PR.
5. Las 18 mediciones finales se corren **una sola vez, en un solo equipo**; el hash del commit medido va en el CSV y en el informe.
6. El commit evaluado se etiqueta `entrega` y su hash va en el informe. Al terminar, el repositorio debe ser accesible para el docente (cambiar de privado a público o invitarlo).

## 13. Prohibido, riesgos y errores típicos

**Prohibido por la guía:** `multiprocessing.Pool`, `ProcessPoolExecutor` u otras bibliotecas de paralelismo en lugar del diseño pedido · trabajadores con `threading` · `sleep()` para simular tiempo ·
una semilla que dependa del PID/trabajador/lote · constantes duplicadas de rutas y costos · enviar objetos de la GUI a los procesos · usar resultados cancelados para decidir la meta o la aceleración.
**No se exige:** `Lock`, `Barrier`, `Semaphore` ni memoria compartida (tampoco hacen falta).

| Riesgo | Efecto | Defensa |
|---|---|---|
| `join()` antes de vaciar la cola de resultados | Bloqueo eterno | Siempre consumir hasta tener todos los `FIN` y recién entonces `join` |
| Orden de sorteos distinto entre secuencial y trabajador | Pierde la equivalencia | Un solo `SimuladorJornada` compartido; prueba con un día a mano |
| Quedan lotes en `cola_tareas` al cancelar | El proceso principal no termina | Drenar `cola_tareas` en `cerrar()` |
| Cerrar la ventana con trabajadores vivos | Procesos huérfanos | `WM_DELETE_WINDOW` → cancelar + cerrar; prueba `active_children()` |
| Usar `Queue.empty()` como única señal de fin | Fin prematuro o eterno | Centinelas + `FIN` por trabajador + conteo de lotes |
| Medir con la GUI abierta, Ollama activo o con otra carga | Tiempos ruidosos | Protocolo del §8; registrar el estado del equipo |
| Python distinto entre integrantes | Resultados distintos para la misma semilla | Fijar la versión menor de Python en el README y registrarla en el CSV de equipo |
| `p = 1` y `p = 0` mal tratados | Fallo del borde de la prueba 4 | Usar `random() < p` (nunca `<=`) y no saltarse el sorteo |
| Interpretar S < 1 como error | Maquillar resultados | Es evidencia para la pregunta 4; se explica, no se oculta |

## 14. Lista final de entrega y autoevaluación con la rúbrica

**Evidencia de cada integrante:** tres personas con commits propios, un PR revisado por otro, un capítulo propio y un aporte explicado en la tabla de contribuciones del informe.
**Repositorio GitHub:** código completo · JSON del caso · dependencias (`requirements.txt`) · README con instalación y ejecución desde terminal · instrucciones de pruebas · CSV de las 18 corridas · capturas de la GUI · identificar el commit evaluado.
**Informe PDF:** integrantes · descripción del modelo · diagrama de clases · flujo de procesos y mensajes · entorno (SO, CPU, RAM, versiones) · validaciones · tabla y gráfica de tiempos · indicadores empresariales · análisis (6 preguntas) ·
conclusiones (sustentar el diagnóstico de la distribución y el comportamiento del paralelismo con resultados y supuestos) · recomendaciones útiles · contribución de cada integrante.
**AVAC:** una entrega con el PDF y el enlace al repo accesible. Sin diapositivas ni exposición.

| Criterio (peso) | Logro completo | Dueño | ¿Listo? |
|---|---|---|---|
| Corrección de la simulación (20 %) | Rutas, tiempos, sorteos, puntualidad, costos y validación correctos | Michael | ☐ |
| Multiprocessing y cierre (35 %) | `Process`, ambas `Queue` y `Event`; lotes correctos; cancelación, errores y cierre verificados | Jordy | ☐ |
| GUI (15 %) | Entradas validadas, controles, progreso, resultados y cancelación **sin congelarse** | Andrés | ☐ |
| Experimentos y análisis (20 %) | 18 registros, comparación reproducible, métricas correctas, análisis técnico y empresarial | Michael | ☐ |
| Diseño y reproducibilidad (10 %) | Clases con responsabilidades justificadas, componentes separados, lógica reutilizable, diagrama y ejecución documentada | Michael (diseño) + Andrés (reproducibilidad) | ☐ |

Recomendaciones de la guía que se aplican: empezar con pocas jornadas, validar antes de medir, consultar colas sin bloquear la interfaz y reservar tiempo para probar cancelación y cierre.

## 15. Por qué se decidió así (para la defensa)

- **¿Por qué `spawn`?** Se comporta igual en cualquier sistema y obliga a diseñar mensajes serializables; evita heredar estado (ventanas, descriptores) por accidente.
- **¿Por qué lotes y acumuladores?** Para pagar la comunicación una vez por lote en vez de una vez por jornada; el trabajo útil por día es muy pequeño (microsegundos).
- **¿Por qué todo entero?** Para que la equivalencia sea **exacta** y no «casi igual»: sumar enteros no depende del orden.
- **¿Por qué semilla `base + id_dia`?** Para que el día `k` dé siempre el mismo resultado sin importar quién lo calcule ni cuándo; permite comparar modos.
- **¿Por qué se cancela entre jornadas y no a mitad?** Porque una jornada a medias no es un resultado válido; así el acumulado siempre contiene solo escenarios completos.
- **¿Por qué `sondear()` sin bloqueo?** La GUI corre en el hilo principal; bloquearse en `get()` congelaría la ventana.
- **¿Por qué la aceleración puede ser < 1?** Crear procesos y mover datos tiene un costo fijo; si el cómputo por día es mínimo, esa sobrecarga domina (Amdahl). Es una conclusión, no una falla.

## 16. Para la defensa (los tres, individual)

Aunque en esta práctica no hay exposición, el docente puede preguntar a cualquiera.
Los tres tienen que poder explicar, **aunque no lo hayan programado**:

1. Por qué cada día es independiente y qué hace la semilla `semilla_base + id_dia`; por qué el orden de sorteos es fijo.
2. El recorrido de una corrida multiproceso: principal → lotes → `cola_tareas` → trabajador → acumulador → `cola_resultados` → consolidación → indicadores.
3. Por qué el trabajador acumula local y manda un resultado por lote.
4. Cómo se cancela sin `terminate()`: evento cooperativo entre jornadas, jornadas completas, drenar tareas.
5. Por qué el `join()` va después de recibir todos los resultados y qué pasaría si va antes.
6. Cómo la GUI no se congela (`after` + `get_nowait`) y por qué solo el proceso principal toca widgets.
7. Cómo se garantiza que secuencial y multiproceso dan **lo mismo** (enteros, rangos, pruebas V04–V06).
8. Por qué la aceleración puede ser menor que 1 con 10 000 días y qué mide la eficiencia.
9. Qué responde el modelo sobre el 95 % y qué limitaciones tiene (§9, pregunta 1).

Cada uno escribe 5 preguntas de estos puntos sobre su propio bloque y se las hace a los otros dos (simulacro del domingo).

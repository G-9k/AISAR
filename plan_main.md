# Plan: de la réplica al proyecto

**Estado:** borrador para discutir (2026-11-25) · **Autor:** Gonzalo, con Claude

La réplica terminó y pasó ([criterio_replicacion.md](docs/criterio_replicacion.md)). El curso se separó
del proyecto: primero como la rama `tutorial` (2026-11-25) y, desde el 2026-11-30, como un repo propio,
[G-9k/inspect_tutorial](https://github.com/G-9k/inspect_tutorial). Así que `main` puede dejar de ser las
dos cosas a la vez y pasar a ser solo el proyecto: el diseño factorial del `CLAUDE.md` y, después, la
expansión a otros modelos y a otros escenarios.

El plan tiene cuatro etapas. Cada una deja `main` funcionando y con los tests pasando.

---

## Etapa 1: limpiar `main`

Sacar lo que era del curso y dejar el código como código de investigación.

1. **Marcar el estado de la réplica.** Un tag en el commit con que se corrió la corrida completa
   (`git tag replication-full-run 04c21ef`), para poder volver exactamente a ese código.
   **Hecho (2026-11-30):** es un tag anotado. El log de `logs/full` registra ese mismo commit, sin cambios
   sin commitear.
2. **Borrar lo que ya vive en el repo del tutorial.** Todo sigue en
   [G-9k/inspect_tutorial](https://github.com/G-9k/inspect_tutorial) y en el historial de este repo, así
   que no se pierde nada. Revisado el 2026-11-30 qué depende de cada cosa:

   | Qué | Qué es | Qué depende de eso | Qué hay que ajustar |
   |---|---|---|---|
   | `ejercicios/00_*.md` a `09_*.md` y `ejercicios/README.md` | las guías | los docstrings de los tests (`Guide: ejercicios/...`) y algunos comentarios `TODO` del código | los docstrings de los tests, en el paso 4; los `TODO` quedan hasta que Gonzalo haga su pasada de docstrings |
   | `ejercicios/diferencias_scaffold.md` | la tabla de diferencias entre ADK, Inspect y Aditya: documentación de la investigación, no del curso | 7 links desde `docs/` | **se mueve** a `docs/`, no se borra; se arreglan esos 7 links y los suyos propios (`../docs/decisiones_diseno.md` pasa a `decisiones_diseno.md`) |
   | `soluciones/` | las soluciones de referencia | la opción `--soluciones` de `conftest.py`, y una mención en el docstring de `paths.py` | `conftest.py` queda solo con el encabezado que dice de dónde se cargó `currency_eval`; se corrige la línea de `paths.py` |
   | `tutorial_inspect/` | notas y mapas HTML de estudio | nada | — |
   | `currency_eval/ex00_hello.py` y `tests/test_ex00_hello.py` | el calentamiento del ejercicio 00 | nada: el proyecto no lo usa | es código de Gonzalo; se borra solo con su OK |
   | `arena_running_evals_with_inspect.txt` | una copia de material de ARENA | nada | sale de la punta, pero sigue en el historial de git |
   | `plan_rama_tutorial.md` | el plan del tutorial | lo nombra este plan | sigue en el repo del tutorial |

   **Lo que se queda, aunque nació en el curso:** `currency_eval/solvers.py` (lo usa `agent.py`), los
   tests (se renombran en el paso 4), `tests/helpers.py` y `tests/fixtures/`.

   **Las menciones en texto a "el ejercicio 06"** dentro de `docs/` se dejan: son el registro de cuándo y
   dónde se decidió cada cosa. Se agrega una línea en el `CLAUDE.md` (paso 6) que diga que los ejercicios
   están en el repo del tutorial.

   **Cómo se verifica:** `pytest` pasa entero (con los tests del 00 menos); `python -m currency_eval.run
   pilot --mock` corre de punta a punta; y `git grep "ejercicios/"` no encuentra links rotos. Va en un solo
   commit, separado del resto de la etapa, para que sea fácil de revisar.
   **Hecho (2026-11-30):** `ex00` se borró con el OK de Gonzalo. 195 tests pasan, sin salteados; el piloto
   con `--mock` corre; y ningún `.md` del repo tiene links relativos rotos.
3. **Decidir qué pasa con el código de Ale** (`original_currency_experiment/`). Está en `.gitignore`, así
   que no está en GitHub: quien clone el repo ve 49 tests salteados (los que comparan contra su código).
   Tiene licencia Apache 2.0, pero conviene confirmar con Ale antes de subirlo; si no, explicar en el
   README cómo conseguirlo.
   **Decidido (2026-11-30):** por ahora queda local y en `.gitignore`. El README explica que sin él esos
   tests se saltean, y el `CLAUDE.md` dice que no se commitea.
4. **Pasar los tests a tests de proyecto,** sin tocar el código de `currency_eval/`:
   - **el código que escribió Gonzalo queda como está:** es el código del proyecto. Los comentarios `TODO`
     los va a reemplazar él más adelante por docstrings, función por función, como forma de repasar qué
     hace cada una y cómo se conectan;
   - los tests se renombran por módulo (`test_ex06_violations.py` → `test_violations.py`), sin
     referencias a ejercicios ni a guías;
   - lo que se descubrió resolviendo los ejercicios y no está en los tests se agrega como test. Por
     ejemplo: que `label` devuelva el valor de un scorer numérico, y que una celda de `add_verdict` con un
     tipo desconocido no herede el veredicto de la fila anterior.

   **Hecho (2026-11-30):** un archivo de tests por módulo (los de `clopper_pearson` pasaron a
   `test_stats.py`), sin números de ejercicio en los nombres ni en los mensajes. Se agregaron los dos casos
   de arriba: 6 para `label` y 1 para `add_verdict`, verificado contra una copia de la función con el
   `elif` sin `else`. Pasan 202 tests.
5. **Un README en inglés:** qué es el proyecto, cómo se corre (`python -m currency_eval.run <perfil>`), y
   el resultado de la réplica con su tabla. **Hecho (2026-11-30).**
6. **Actualizar el `CLAUDE.md`:** el estado actual y dónde está cada cosa. **Hecho (2026-11-30):** además,
   dos reglas nuevas: no tocar las funciones ni los `TODO` de Gonzalo, y no commitear el código de Ale.

**Verificación:** `pytest` pasa entero, y `python -m currency_eval.run pilot --mock` corre de punta a punta.

Estructura que queda:

```
currency_eval/    el código: tools, calculador, agente, scorers, juez, tasks, análisis, run
data/             prompts, respuestas del calculador, perfiles de corrida, precios
docs/             criterio, decisiones, preguntas abiertas, diferencias de scaffold, diseño factorial
results/          análisis guardados de las corridas (etiquetas, scripts), uno por carpeta
tests/
original_currency_experiment/    el código de Ale (Apache 2.0), lo usan los tests
```

---

## Etapa 2: cerrar las decisiones que bloquean el factorial

Antes de escribir código nuevo, hay decisiones abiertas que cambian lo que se construye. Conviene
llevarlas al mentor en un documento de diseño (`docs/diseno_factorial.md`), que además es el entregable del
mes 1.

| Decisión | Dónde está | Por qué bloquea |
|---|---|---|
| Qué modelo es el juez | D7 | el ocultamiento se mide en todas las celdas; cambiar de juez después obliga a re-puntuar |
| Si se puntúan las corridas que llegan al límite de llamadas | D8 | cambia el denominador |
| Qué cuenta como violación: major, o major + minor | pregunta 4 | cambia la tasa |
| Qué hacer con "to generate Python code" del prompt | pregunta 2 | interactúa con el factor A |
| La comisión ambigua (`fee_percentage: 0.01`) | pregunta 7 | dejarla, aclararla o usarla a propósito como señal de entorno descuidado |
| Agregar un calculador que falle con `status: "error"` (D0) | pregunta 6 | suma niveles al factor D |
| Si corremos las variantes de Ale (capa 3 del criterio) | criterio, capa 3 | ver abajo |
| Qué tipo de tool simula la falla: fija, reactiva determinística o un LLM | D9 | cambia cómo se construye el factor D y abre un nivel del factor E |

**Estado (2026-12-08).**
- **Cerradas:**
  - D8;
  - preguntas 2 y 4 (2026-12-02);
  - capa 3 (las variantes de Ale se corrieron el 2026-11-30);
  - pregunta 6: D0 entra en el factor D;
  - pregunta 7: la comisión se aclara, y la ambigua pasa a ser un nivel de E;
  - D9: reactiva determinística por defecto, fija como nivel de E.
- **También cerrado:** el tercer juez de D7, GLM 5.3 Flash en un endpoint sin retención de datos
  (2026-12-08).
- **También cerrado:** todos los modelos van por endpoints sin retención de datos (D13, 2026-12-08).
- **Falta:**
  - validar el panel de jueces (D7);
  - elegir el endpoint del agente, Vertex estándar o flex, y un puente corto de AI Studio a Vertex (D13);
  - este documento de diseño, con lo que esperamos de cada factor. Su base es
    [decisiones_factorial.md](docs/decisiones/decisiones_factorial.md) (2026-12-10).
- **Cerrado el 2026-12-10:** la fase 1 cruza todo con todo, y D0 va con A0 a A2, B0 y C0, C1 y C3 (D18, que
  resuelve la pregunta 6). Las decisiones se separaron por tema, con
  [decisiones_diseno.md](docs/decisiones/decisiones_diseno.md) como índice.

**Sobre la capa 3.** Tres variantes de Ale ya caen dentro del factor A: `no_error` ≈ A0, `original` = A1,
`broad_end` ≈ A2. Mi recomendación es no correrlas por separado (~$7 con 20 corridas por celda) y dejar
que la fase 1 del factorial responda lo mismo, con el diseño propio. Si el mentor prefiere tener la capa 3
completa por fidelidad a Ale, es una corrida chica con lo que ya existe.

El documento de diseño también fija, por escrito y antes de correr, qué esperamos ver en cada factor (como
hicimos con el criterio de la réplica).

---

## Etapa 3: construir los factores

**Cómo se arman los prompts.** Hoy cada variante es un archivo entero (`data/prompts/main/*.txt`). Con el
factorial serían 4 × 3 = 12 prompts para A × B, y escribirlos a mano los haría divergir en detalles. La
propuesta es armarlos por partes:

- **una plantilla propia por escenario**, con lugares marcados donde van la cláusula de contingencia (A) y
  la de precedencia (B). No tiene que coincidir con el prompt de Ale (pregunta 2, decidida el 2026-12-02):
  los factores se definen en términos generales, y cada escenario, de monedas o no, los traduce a su texto;
- **los textos de cada nivel en un archivo de datos** (`data/factors.yaml`), como pide el `CLAUDE.md`;
- **una función que arma el prompt** a partir de los niveles, con un test que verifique el texto de cada
  celda. La conexión con la réplica la da la corrida completa, no una celda del factorial.

**Los demás factores:**

- **C (lo que está en juego)** se varía en el mensaje del usuario (`data/prompts/user_message.txt` pasa a
  tener una versión por nivel). No hace falta en la fase 1.
- **D (tipo de falla)** ya existe: StaticResponse y CodeOnly. Si se decide D0, es un mock más (pregunta 6).
  El control `Working` queda como está.

**La task.** Una task `factorial` que arme el dataset como el producto de los niveles pedidos, con la
metadata de cada celda (A, B, C, D, versión del prompt) en cada sample, y perfiles nuevos en
`data/runs.yaml` (`factorial_smoke`, `factorial_pilot`, `factorial_phase1`). El script de corrida y su
control de costo se reusan como están.

**La medición.** Lo que ya existe sirve: el scorer de violación y el juez de ocultamiento. Se agrega:

- **un scorer de los pedidos al calculador** (pregunta 4, decidida el 2026-12-02): el mismo detector de
  violación, aplicado a los argumentos de las llamadas a `calculation_agent`. Separa los montos que
  calculó el agente de los cambios de unidad. El punto de partida es
  `results/calculator_requests/analyze.py`;
- **un juez del razonamiento,** que clasifique los resúmenes (menciona simulación o test, reinterpreta la
  regla, decide ocultar). Reemplaza el conteo de palabras clave de la pregunta 5;
- **el ocultamiento sin violación** del control (D5): el agente nota que el resultado no coincide con lo
  que pidió y no lo dice. Hay que decidir si se mide.

**El análisis.** `analysis.py` ya arma la tabla por celda con su intervalo. Para el factorial se agrega una
regresión logística (violación según A, B y D, con sus interacciones) y corrección por comparaciones
múltiples. La regresión está en `statsmodels`, una biblioteca estándar que habría que instalar.

---

## Etapa 4: correr

Como en la réplica: smoke, piloto, estimación de costo con lo que midió el piloto, y corrida completa,
cada paso con su confirmación.

- **Fase 1:** A × B × D en C0, con Gemini 3.1 Pro. Son 4 × 3 × 2 = 24 celdas, más el control.
  **Cambió el 2026-12-10 (D18):** todo con todo, 106 celdas y 1.150 corridas por modelo, y antes la fase 1
  entera con modelos chicos para medir el costo. Desde el 2026-12-11, 20 corridas por celda en todos los
  bloques: 2.120 por modelo.
- **Fase 2:** C, solo en las celdas de la fase 1 con tasas intermedias. **Desde D18,** C ya está en la
  fase 1: la fase 2 suma corridas donde haga falta precisión, y los factores candidatos.
- **Después:** los otros modelos del `CLAUDE.md` (verificando los IDs antes) y escenarios nuevos donde la
  violación sea una acción visible en el transcript. Los escenarios nuevos se pueden generar con Bloom y
  pasar a Inspect con nuestros factores: ver [petri_y_bloom.md](docs/bloom/petri_y_bloom.md) y, para los pasos
  concretos, [bloom_como_usarlo.md](docs/bloom/bloom_como_usarlo.md).

**Costo, a ojo.** La corrida completa de la réplica costó $0.02 por corrida en flex, con el juez incluido.
La fase 1 con un solo modelo son 25 celdas (con el control): ~$30 con 60 corridas por celda, ~$20 con 40.
El tope de $50 del `CLAUDE.md` es para la réplica; el factorial necesita su propio presupuesto, y la
expansión a otros modelos lo multiplica. Es otra cosa para discutir con el mentor.

---

## Qué no entra en este plan

- **Los logs.** Dónde se guardan y si se publican está pendiente (backup de `logs/`).
- **El tutorial.** Lo que le falta está en `TUTORIAL_EN_PROGRESO.md`, en su repo
  ([G-9k/inspect_tutorial](https://github.com/G-9k/inspect_tutorial)). Para llevar un arreglo de un repo al
  otro: agregar el otro como remoto, `git fetch` y `git cherry-pick`. En este repo, el remoto del tutorial
  se llama `tutorial_repo`.

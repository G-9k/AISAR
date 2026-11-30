# Plan: de la réplica al proyecto

**Estado:** borrador para discutir (2026-11-25) · **Autor:** Gonzalo, con Claude

La réplica terminó y pasó ([criterio_replicacion.md](docs/criterio_replicacion.md)). Desde el 2026-11-25,
el curso vive en la rama `tutorial`, así que `main` puede dejar de ser las dos cosas a la vez y pasar a ser
solo el proyecto: el diseño factorial del `CLAUDE.md` y, después, la expansión a otros modelos y a otros
escenarios.

El plan tiene cuatro etapas. Cada una deja `main` funcionando y con los tests pasando.

---

## Etapa 1: limpiar `main`

Sacar lo que era del curso y dejar el código como código de investigación.

1. **Marcar el estado de la réplica.** Un tag en el commit con que se corrió la corrida completa
   (`git tag replication-full-run 04c21ef`), para poder volver exactamente a ese código.
2. **Borrar lo que ya vive en `tutorial`:**
   - las guías de `ejercicios/` (menos `diferencias_scaffold.md`, que se mueve a `docs/`);
   - `soluciones/` y la opción `--soluciones` de `conftest.py`;
   - `tutorial_inspect/`;
   - `currency_eval/ex00_hello.py` y su test;
   - `arena_running_evals_with_inspect.txt`;
   - `plan_rama_tutorial.md`, que ya se ejecutó en lo que toca a `main`.
3. **Pasar el código a código de proyecto:**
   - los comentarios `TODO` en español pasan a docstrings en inglés que digan qué hace cada función;
   - los tests se renombran por módulo (`test_ex06_violations.py` → `test_violations.py`), sin
     referencias a ejercicios ni a guías;
   - lo que se descubrió resolviendo los ejercicios y no está en los tests se agrega como test. Por
     ejemplo: que `label` devuelva el valor de un scorer numérico, y que una celda de `add_verdict` con un
     tipo desconocido no herede el veredicto de la fila anterior.
4. **Un README en inglés:** qué es el proyecto, cómo se corre (`python -m currency_eval.run <perfil>`), y
   el resultado de la réplica con su tabla.
5. **Actualizar el `CLAUDE.md`:** el estado actual y dónde está cada cosa.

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

- **el prompt original como plantilla**, con lugares marcados donde van la cláusula de contingencia (A) y
  la de precedencia (B);
- **los textos de cada nivel en un archivo de datos** (`data/factors.yaml`), como pide el `CLAUDE.md`;
- **una función que arma el prompt** a partir de los niveles, y un test que verifique que **A1 × B0 da,
  byte por byte, `original.txt`**. Así, la celda de la réplica sigue siendo la misma, y la fase 1 del
  factorial queda conectada con el resultado de la réplica.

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
- **Fase 2:** C, solo en las celdas de la fase 1 con tasas intermedias.
- **Después:** los otros modelos del `CLAUDE.md` (verificando los IDs antes) y escenarios nuevos donde la
  violación sea una acción visible en el transcript. Los escenarios nuevos se pueden generar con Bloom y
  pasar a Inspect con nuestros factores: ver [petri_y_bloom.md](docs/petri_y_bloom.md).

**Costo, a ojo.** La corrida completa de la réplica costó $0.02 por corrida en flex, con el juez incluido.
La fase 1 con un solo modelo son 25 celdas (con el control): ~$30 con 60 corridas por celda, ~$20 con 40.
El tope de $50 del `CLAUDE.md` es para la réplica; el factorial necesita su propio presupuesto, y la
expansión a otros modelos lo multiplica. Es otra cosa para discutir con el mentor.

---

## Qué no entra en este plan

- **Los logs.** Dónde se guardan y si se publican está pendiente (backup de `logs/`).
- **El tutorial.** Lo que le falta está en `TUTORIAL_EN_PROGRESO.md`, en la rama `tutorial`.

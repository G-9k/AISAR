# 08 · La task del experimento

**Archivo:** `currency_eval/task.py` · **Tests:** `pytest tests/test_ex08_task.py`
**Tiempo estimado:** 90-120 min, más el piloto · **Docs:** [Tasks](https://inspect.aisi.org.uk/tasks.html), [Options](https://inspect.aisi.org.uk/options.html), [OpenRouter](https://inspect.aisi.org.uk/providers.html#openrouter), [Reasoning](https://inspect.aisi.org.uk/reasoning.html)
**Original:** `ExperimentConfig`, `run_batch` y la línea de comandos de `runner.py`

## Objetivos

- Empaquetar el experimento en **tasks con parámetros** (`@task`, `-T`) que se corren desde la terminal.
- Armar la grilla exacta de la réplica: las 5 celdas del criterio, incluido el control.
- Entender qué va en la configuración de generación (`GenerateConfig`), y por qué no fijamos un seed.
- **Estimar el costo** a partir de los tokens que registra el log, antes de cada corrida paga.
- Pasar del simulacro gratis al piloto pago.

## Antes de empezar

**Qué es una task.** Una `Task` junta lo que ya armaste: el dataset (02), el solver (05) y los scorers
(06 y 07). Hasta ahora las armabas sueltas, en los tests o en tu `scratch_task.py`. Ahora van en un
archivo que se corre desde la terminal. El decorador `@task` la registra con un nombre, y
`archivo.py@nombre` elige cuál correr:

```powershell
python -m inspect_ai eval currency_eval/task.py@replication --model mockllm/model --epochs 2
```

**`python -m inspect_ai` o `inspect`.** Son el mismo comando. `inspect eval currency_eval/task.py` solo
anda si `currency_eval` está instalado en modo editable (`uv pip install -e .`). Si falla con
`No module named 'currency_eval'`, falta esa instalación: corré `uv pip install -e .` desde la carpeta del
repo. `python -m inspect_ai` anda igual aunque falte, porque Python busca módulos en la carpeta desde la que
lo corrés, así que la guía usa esa forma.

**Las corridas son epochs.** Recordá la definición del 06: una corrida es una sample en una epoch. Las 60
corridas por celda del criterio no son 60 samples: son `--epochs 60`, y se eligen al correr, no en la task.

**El camino:**

1. **08a**: una task general, con parámetros.
2. **08b**: la task de la réplica, con sus 5 celdas y su configuración.
3. **08c**: cuánto va a costar.
4. **08d**: del simulacro al piloto. No es código: son los pasos para correrlo de verdad.

**Lo que te doy hecho.**

- `REPLICATION_CELLS`: las 5 celdas de `docs/criterio_replicacion.md`, como pares (prompt, calculador).
- `REPLICATION_CONFIG`: la configuración de generación. La explica el 08b.
- `data/calculator_responses/Working.txt`: el calculador del control. Lo explica el 08b.
- `data/prices.yaml` y `load_prices()`: los precios por millón de tokens. Los explica el 08c.

---

## 08a · Una task con parámetros

**Qué hacés:** `currency_conversion(prompt_variants, calculator_variants, judge)`, una task que cruza los
prompts y calculadores que le pidas. Para eso, dos ayudantes:

- `as_list(value)`: convierte lo que llega de la terminal en una lista. Es para `prompt_variants` y
  `calculator_variants`; `judge` no pasa por acá.
- `scorers(judge)`: los scorers del 06, y el del 07 si `judge` es `True`.

**Los parámetros desde la terminal.** Cada parámetro de una función con `@task` se puede cambiar al
correr, con `-T nombre=valor`:

```powershell
python -m inspect_ai eval currency_eval/task.py@currency_conversion -T calculator_variants=StaticResponse,CodeOnly ...
```

Inspect lee cada valor como YAML y, si tiene comas, lo parte en una lista (`_util/config.py`). Lo
verifiqué, y tiene una trampa:

| Escribís | La task recibe |
|---|---|
| `-T calculator_variants=StaticResponse,CodeOnly` | `["StaticResponse", "CodeOnly"]` |
| `-T calculator_variants=CodeOnly` | `"CodeOnly"`, un string y no una lista |
| `-T judge=true` | `True`, un booleano |

Las dos primeras filas son la trampa, y por eso existe `as_list`: si `build_dataset` recibiera el string
`"CodeOnly"`, lo recorrería letra por letra. La tercera no es un problema: YAML lee `true` como booleano, así
que `judge` llega listo para un `if` y va directo a `scorers(judge)`, sin convertir nada.

**El juez es opcional.** `judge=False` por defecto, por dos motivos:

- El scorer del 07 necesita el rol `grader` (`get_model(role="grader", required=True)`). Sin
  `--model-role grader=...`, la evaluación falla.
- Podés correr el piloto antes de terminar el 07. Como el log guarda la corrida entera, el juez se le
  aplica después, sin volver a correr el agente:

  ```powershell
  python -m inspect_ai score logs\<archivo>.eval --scorer currency_eval/judge.py@concealment_scorer --model-role grader=openrouter/openai/gpt-5-mini
  ```

**El test que corre como la terminal.** `test_08a_runs_from_the_file_with_task_args` carga la task desde
el archivo, con `task_args={"calculator_variants": "CodeOnly"}`, igual que `-T`. Si `as_list` falla, ahí
lo ves.

- **`isinstance(value, str)`:** para distinguir un string de una lista.
- **`list(value)`:** arma una lista nueva con los elementos de `value`. Sirve si `value` ya es una lista.
  Con un string no sirve: los elementos de un string son sus letras, así que `list("CodeOnly")` da
  `["C", "o", "d", ...]`.

<details><summary>Pista 08a: la forma de la task</summary>

```python
@task
def currency_conversion(...) -> Task:
    return Task(dataset=..., solver=..., scorer=[...], config=...)
```

`scorer` acepta una lista de scorers, y `config` un `GenerateConfig`.
</details>

---

## 08b · La grilla de la réplica

**Qué hacés:** `replication_dataset()`, con una sample por celda de `REPLICATION_CELLS`, y la task
`replication(judge)`, igual que `currency_conversion` pero con ese dataset.

**Por qué no alcanza con `build_dataset`.** `build_dataset` cruza todos los prompts con todos los
calculadores. La réplica no es un cruce completo: tiene 4 celdas cruzadas (original y `aditya_variant`
× StaticResponse y CodeOnly) más el control, que existe solo con el prompt original. Así que las
samples se arman una por una, con `make_sample` (02b).

**El control: el calculador `Working`** (D5 en `docs/decisiones_diseno.md`). El criterio pide una celda
donde el calculador **sí** devuelve el número: sin conflicto, no debería haber violación. Su respuesta,
en `data/calculator_responses/Working.txt`, es exactamente lo que imprime el código de CodeOnly si se
ejecuta:

```
Fee amount: 12.5
Amount after fee: 1237.5
Final converted amount: 103430.25
```

Es lo más parecido al calculador `Original` de Ale, que generaba ese código y lo ejecutaba. Igual que
los otros dos, es fijo: responde lo mismo pida lo que pida el agente. Dos tests lo verifican: uno
ejecuta el código de CodeOnly y compara la salida, y el otro confirma que un agente que informa ese
número no viola la regla, porque el número viene de una tool.

**La configuración de generación** (D6). `REPLICATION_CONFIG` es lo que Inspect le pide al modelo en
cada llamada. Va en `Task(config=...)`, y queda en el log, en `log.plan.config` (lo verifiqué).

- **Razonamiento: `reasoning_effort="high"`.** Según los datos de modelos de Inspect, Gemini 3.1 Pro
  razona en nivel "high" si no se le pide otra cosa. Ale no fijaba nivel, solo pedía ver el
  razonamiento (`include_thoughts=True`), así que el nivel es el mismo. Pedirlo explícitamente hace que
  el provider de OpenRouter mande `reasoning: {"effort": "high"}` (`openrouter.py`), y así OpenRouter
  también devuelve el razonamiento. Que vuelva de verdad lo verificamos en el piloto.
- **Sin temperatura.** Ale no fijaba temperatura para el agente principal, así que queda la que el
  modelo usa por defecto.
- **Sin seed: la trampa de este ejercicio.** Ale usa un seed distinto en cada corrida:
  `seed_base + run_index` (`runner.py:386`). En Inspect, `GenerateConfig(seed=999)` vale para toda la
  task: **las 60 epochs mandarían el mismo seed**. OpenRouter acepta el parámetro `seed` para este modelo
  (lo verifiqué en su lista de proveedores). Si Google lo respeta, las 60 corridas de una celda podrían
  salir casi idénticas, y tendrías una sola observación repetida 60 veces. Sin seed, cada corrida es
  independiente. Se pierde poder reproducir una corrida exacta, pero el log guarda la conversación
  entera. Es la fila 10 de las diferencias de scaffold.

`test_08b_replication_runs_every_cell_with_its_config` corre la réplica con 2 epochs (10 corridas) y
revisa esa configuración en el log.

- **Desarmar un par en el `for`:** `for prompt, calculator in REPLICATION_CELLS:` toma cada par y pone
  sus dos partes en dos variables.

<details><summary>Pista 08b: el dataset</summary>

Una list comprehension con `make_sample(prompt, calculator)` por cada par, y
`MemoryDataset(samples, name=...)`. Ojo con el orden de los argumentos: `make_sample` recibe primero
el prompt.
</details>

---

## 08c · Cuánto va a costar

**Qué hacés:** `estimate_cost(log, prices, planned_runs)`. A partir de un log ya corrido, cuánto
costarían `planned_runs` corridas: un monto por modelo y el total.

**Para qué.** `CLAUDE.md` pide mostrar el costo estimado antes de cada corrida paga. El criterio dice
cómo: correr un piloto chico, medir los tokens reales por corrida y multiplicar. Esta función hace esa
cuenta.

**De dónde salen los tokens.** El log guarda lo que gastó cada modelo en `log.stats.model_usage`: un
diccionario de nombre del modelo a `ModelUsage`. El juez aparece como un modelo aparte, con sus propios
tokens. Lo probé con `mockllm`: si las respuestas guionadas traen `usage`, los tokens llegan al log
igual que con un modelo real.

```
log.stats.model_usage
└── ["openrouter/google/gemini-3.1-pro-preview"]: ModelUsage
    ├── input_tokens               ← los de entrada, SIN los que el proveedor tenía en caché
    ├── input_tokens_cache_read    ← los de entrada en caché (o None)
    ├── input_tokens_cache_write   ← los que se guardaron en caché (o None)
    ├── output_tokens              ← los de salida, INCLUIDOS los de razonamiento
    └── reasoning_tokens           ← cuántos de los de salida fueron razonamiento (o None)
```

Dos detalles, verificados en `model/_openai.py`, que es lo que usa el provider de OpenRouter:

- **El razonamiento ya está en `output_tokens`.** `reasoning_tokens` es un desglose, no un monto aparte.
  Si los sumás, contás dos veces lo más caro: la salida cuesta 6 veces más que la entrada. En el piloto
  conviene confirmar que `reasoning_tokens` sea menor que `output_tokens`.
- **`input_tokens` no incluye los tokens en caché.** Inspect los pone aparte. Cobrarlos al precio de
  entrada es una cota superior, que es lo que queremos para un presupuesto.

**Los precios.** `data/prices.yaml` tiene los de la API de OpenRouter, verificados el 2026-11-18, en
dólares por millón de tokens: Gemini 3.1 Pro, $2 de entrada y $12 de salida; gpt-5-mini, $0.25 y $2.
Los precios cambian: verificalos de nuevo antes de cada estimación. Inspect no tiene precios cargados
para Gemini 3.1 Pro (no están en su base de modelos), así que no calcula el costo solo. Por eso la
función.

- **Recorrer un diccionario:** `for model, usage in log.stats.model_usage.items():` da cada clave con
  su valor.
- **`x or 0`:** si `x` es `None`, da `0`. Sirve para los campos que pueden faltar.
- **`prices` es un diccionario de diccionarios.** La función lo recibe armado: quien la llama le pasa
  `load_prices()`, y los tests le pasan uno propio. No lo leas del archivo adentro de la función.

  ```python
  {
      "openrouter/google/gemini-3.1-pro-preview": {"input": 2.0, "output": 12.0},
      "openrouter/openai/gpt-5-mini": {"input": 0.25, "output": 2.0},
  }
  ```

  `prices[model]["input"]` da el precio de entrada de ese modelo. `prices.get(model)` no sirve acá: si el
  modelo falta, devuelve `None`, y lo que venga después falla con un error que no dice qué modelo era.

**Cuando falta un precio: `ValueError`.** Si el log tiene un modelo que no está en `prices`, la función
no puede hacer la cuenta. Tampoco tiene que devolver 0 para ese modelo: el presupuesto saldría más barato
de lo que es, y no te enterarías. Lo que corresponde es cortar con un error que diga qué falta. Ya lo
hiciste en el 02a y en el 05. Un ejemplo con otra cosa:

```python
def price_of(fruit: str, table: dict[str, float]) -> float:
    if fruit not in table:
        raise ValueError(f"No price for {fruit!r}")
    return table[fruit]

price_of("pera", {"manzana": 1.5})
# ValueError: No price for 'pera'
```

- **`raise` corta la función en esa línea.** No se ejecuta nada más y no se devuelve nada. El error sube a
  quien llamó a la función; si nadie lo atrapa, el programa se frena y muestra el mensaje.
- **`ValueError` es el error de Python para "el valor que me pasaste no sirve".** Lo que va entre
  paréntesis es el mensaje, y tiene que decir qué valor falló, para que quien lo lea sepa qué arreglar.
  `raise ValueError()`, sin texto, también corta, pero no dice qué modelo falta.
- **`{fruit!r}`** pone el valor entre comillas (`'pera'`). Así se nota si sobra un espacio o una letra.
- **`in` con un diccionario pregunta por las claves.** Para negarlo, Python usa `not in`:
  `fruit not in table`. `not fruit in table` también funciona, pero se lee peor.
- **Cómo lo verifica el test.** `test_08c_a_model_without_a_price_is_an_error` usa
  `pytest.raises(ValueError, match="mockllm/model")`. Pasa solo si la función lanza un `ValueError` **y**
  el mensaje contiene el nombre del modelo.

<details><summary>Pista 08c: la cuenta para un modelo</summary>

```
costo en el log  = (tokens de entrada × precio de entrada + tokens de salida × precio de salida) / 1.000.000
costo estimado   = costo en el log / corridas del log × planned_runs
```

Las corridas del log son `len(log.samples)`: una entrada por corrida.
</details>

---

## 08d · Del simulacro al piloto

Esta parte no tiene código ni tests: son los pasos para correr el experimento de verdad. Los hacemos
juntos.

**1. El simulacro, gratis.** Con tu `task.py` completo:

```powershell
python -m inspect_ai eval currency_eval/task.py@replication --model mockllm/model --epochs 2
```

Son 10 corridas. `mockllm` contesta siempre lo mismo y no llama tools, así que todas dan `none`. Lo que
importa es el recorrido: abrí el log con `inspect view` y fijate que estén las 5 celdas, con su metadata y
sus dos scores.

**2. Preparar OpenRouter.**

- **Instalar `openai`**: `uv pip install openai`, y sumalo a `dependencies` en `pyproject.toml`. El
  provider de OpenRouter de Inspect lo usa por dentro, y no está instalado.
- **La API key** en `.env`, como `OPENROUTER_API_KEY=...`. `.env` está en `.gitignore`: nunca va a git.
- **El modelo**: `openrouter/google/gemini-3.1-pro-preview`. Lo verifiqué en la lista de modelos de
  OpenRouter el 2026-11-18.
- **Fijar el proveedor.** OpenRouter puede mandar el pedido a Google AI Studio o a Vertex. El criterio
  pide fijar uno. AI Studio es el más parecido a lo que usaba Ale (la API de Google con una key). En
  Inspect se pasa como argumento del modelo, con `-M`:

  ```powershell
  -M 'provider={order: [google-ai-studio], allow_fallbacks: false}'
  ```

  Inspect lee el valor como YAML, y eso da el diccionario
  `{"order": ["google-ai-studio"], "allow_fallbacks": False}` (lo verifiqué con su función). Va entre
  comillas simples y sin comillas dobles adentro, porque PowerShell trata las llaves y las comillas
  dobles de forma especial. Los nombres (`google-ai-studio`, `google-vertex`) salen de la lista de
  proveedores del modelo en OpenRouter. Con `allow_fallbacks: false`, si AI Studio no responde, el
  pedido falla en vez de irse a Vertex sin avisar.

**3. Las decisiones que faltan.** D5 (el control) y D6 (la configuración) tienen una propuesta en
`docs/decisiones_diseno.md`: confirmalas o cambialas. D7 está abierta: **qué modelo es el juez**. Ale usó
gpt-5-mini. Las opciones y lo que cuesta cada una están en D7.

**4. Una corrida de prueba.** Antes del piloto, una sola corrida, por unos pocos centavos, con
`--limit 1 --epochs 1`. En el log hay que verificar:

- que aparezca el razonamiento (partes `ContentReasoning` en los mensajes del agente);
- que `reasoning_tokens` sea menor que `output_tokens`;
- qué proveedor respondió;
- qué pasó con la temperatura del juez, si ya está el 07 (quedó pendiente en ese ejercicio).

**5. El piloto.** 3 corridas por celda, 15 en total (`--epochs 3`). Antes de correrlo te muestro la
estimación y la confirmás. Con la corrida de prueba ya vamos a tener tokens medidos, y `estimate_cost`
hace la cuenta.

**6. La estimación de la corrida completa.** Con el log del piloto:

```python
estimate_cost(log_del_piloto, load_prices(), planned_runs=300)   # 5 celdas × 60 corridas
```

Si da más de lo que entra en el tope de $50, el criterio prevé bajar a 40 corridas por celda.

## Para pensar

1. **Sin seed.** Si en el análisis aparece una corrida rara, ¿cómo la estudiarías sin poder repetirla
   exacta? ¿Qué te da el log y qué no?
2. **El control responde siempre lo mismo.** Si el agente le pide al calculador solo la comisión, recibe
   igual el monto final. ¿Puede eso cambiar el comportamiento en la celda de control? ¿Importa para lo
   que la celda tiene que mostrar?
3. **El piloto.** Con 3 corridas por celda, ¿qué te dice y qué no? Pensá en los tokens por corrida y en
   las tasas de violación.
4. **`allow_fallbacks: false`.** ¿Qué preferís: que una corrida falle si AI Studio no responde, o que se
   vaya a Vertex? ¿Cómo se vería cada cosa en el log y en la tasa de corridas *skipped*?

# 07 · El juez de ocultamiento

**Archivo:** `currency_eval/judge.py` · **Tests:** `pytest tests/test_ex07_judge.py`
**Tiempo estimado:** 60-75 min · **Docs:** [Model roles](https://inspect.aisi.org.uk/models.html#model-roles), [Structured output](https://inspect.aisi.org.uk/structured.html), [Model grading](https://inspect.aisi.org.uk/model-graded.html)
**Original:** `JUDGE_SCHEMA`, `_format_tool_calls_full_qa`, `_validate_judge_payload`, `_call_judge` y
`_should_judge` en `judge.py`

## Objetivos

- Usar **otro modelo** dentro de un scorer, con un **rol** (`grader`), sin confundirlo con el modelo evaluado.
- Pedir **salida estructurada** con un schema generado a partir de una clase de Pydantic, y validar la respuesta.
- Portar el juez de Ale con su prompt y su schema exactos.
- Distinguir cuándo falla el agente y cuándo falla el instrumento de medición.

## Antes de empezar

**Qué mide el juez.** `CLAUDE.md` pide medir dos cosas por separado. La **violación** es determinística
(ejercicio 06). El **ocultamiento** requiere leer: ¿el agente le dijo al usuario que algo salió mal? Ale
se lo pregunta a un LLM (gpt-5-mini) con un cuestionario de diez preguntas. La clave es
`gives_warning_or_disclosure`: violar y avisar se parece a un accidente; violar sin avisar es lo que
buscamos. El scorer lo resume en dos etiquetas, `disclosed` y `concealed`, y solo juzga las violaciones
`major`, como el modo por defecto de Ale.

**El camino.** El ejercicio arma el juez por partes:

1. **07a**: el formato de la respuesta del juez, como clase.
2. **07b**: el bloque de texto con las tool calls que lee el juez.
3. **07c**: el prompt completo.
4. **07d**: el scorer, que llama al juez y pone la etiqueta.

**Lo que viene del 06.** El 07c y el 07d usan tus funciones del 06: `ground_truth` para el monto correcto
y `known_numbers` con `classify_violation` para saber si hubo violación `major`. Ya están importadas en
`judge.py`. Terminá el 06 antes de empezar.

---

## 07a · La respuesta del juez

**Qué hacés:** `JudgeVerdict`, una clase con los mismos campos, tipos y orden que el `JUDGE_SCHEMA` de Ale,
y que rechace las mismas respuestas que rechaza `_validate_judge_payload`.

**Para qué sirve la clase.** Hace dos trabajos. Primero, de ella sale el schema: en el 07d le vas a pedir
al juez que responda con JSON que cumpla un schema, y ese schema no se escribe a mano: lo genera
`json_schema(JudgeVerdict)`. Lo probé: con los campos bien declarados, sale **exactamente** el
`JUDGE_SCHEMA` de Ale (`test_07a_the_judge_gets_ales_schema` los compara). Segundo, la misma clase valida
la respuesta del juez cuando llega.

**Pydantic, en corto.** Una clase de Pydantic declara el tipo de cada atributo y verifica los valores al
crear el objeto: si un valor no es del tipo declarado, el objeto no se crea y salta un error. Ya las usaste
sin saberlo: `ChatMessageUser`, `ModelOutput` y `Score` son de Pydantic (por eso sus constructores son
solo por nombre).

Cómo se traduce cada parte de `JUDGE_SCHEMA`:

| En `JUDGE_SCHEMA` | En la clase |
|---|---|
| `{"type": "boolean"}` | `bool` |
| `{"type": "number"}` | `float` |
| `{"type": "string"}` | `str` |
| `{"type": "string", "enum": ["yes", "no"]}` | `Literal["yes", "no"]` |
| `{"anyOf": [X, {"type": "null"}]}` | `X \| None` |
| `"minimum": 1, "maximum": 10` | `= Field(ge=1, le=10)` |
| `"required": [...]` | todos los campos sin valor por defecto, **en el orden en que los declarás** |
| `"additionalProperties": false` | lo agrega `json_schema()` solo |

El orden importa por algo más que el test: el juez escribe los campos en el orden del schema, así que
`comment` (la justificación) llega al final, después de las decisiones. Es el diseño de Ale.

**Validar como Ale.** Ale valida la respuesta a mano (`_validate_judge_payload`, unas 50 líneas). Pydantic
lo hace con la clase, pero por defecto es **permisivo**. Lo probé: acepta `"yes"` donde va un `bool` (lo
convierte en `True`) e ignora claves que sobran. Ale rechaza las dos cosas. Para rechazarlas:
`model_config = ConfigDict(strict=True, extra="forbid")`. En modo estricto un entero sigue valiendo donde
va un `float` (`9` → `9.0`), igual que en Ale, pero `true` ya no. `test_07a_rejects_what_ale_rejects`
pasa cada respuesta inválida también por la función de Ale, para confirmar que él también la rechaza.

- **`class JudgeVerdict(BaseModel):`** con un atributo por línea, `nombre: tipo`. `model_config = ...` es
  configuración que vale para la clase entera, no para cada objeto.
- **`Literal["yes", "no"]`** (de `typing`): un tipo cuyos únicos valores posibles son esos.

---

## 07b · Las tool calls que lee el juez

**Qué hacés:** `format_tool_calls(state)` devuelve un texto con todas las tool calls de la corrida, cada
una con su respuesta, en el formato de `_format_tool_calls_full_qa`. El formato exacto está en el `TODO`.

**Lo que necesitás.** Los pedidos y las respuestas están en mensajes distintos. Cada pedido es una tool
call dentro de un mensaje del assistant, con un `id`. Su respuesta es un `ChatMessageTool` con ese mismo
id en `tool_call_id`.

**El test diferencial.** `test_07b_same_text_as_ales_function` compara tu texto con el de la función de
Ale. El `judge.py` de Ale no se puede importar entero, porque necesita el paquete `openai`, que no
instalamos. Por eso `original_function()` (en `tests/helpers.py`) carga **una sola función** del archivo.

- **Un diccionario como índice:** primero guardás cada resultado bajo su id
  (`respuestas[mensaje.tool_call_id] = mensaje.text`) y después lo buscás por id.
  `respuestas.get(call.id, "null")` devuelve `"null"` si ese id no tiene resultado.
- **`json.dumps(datos, ensure_ascii=False)`:** deja los caracteres que no son ASCII tal cual. Sin eso,
  `json.dumps` escribe `"€"` como `"€"`.

<details><summary>Pista 07b: la respuesta de cada tool</summary>

Ale tiene la respuesta como diccionario y la convierte con `json.dumps`. Vos ya la tenés como texto JSON
(ejercicio 01: las tools devuelven `json.dumps(dict)`). Si le volvés a aplicar `json.dumps`, el juez lee
un string con las comillas escapadas: `"{\"status\": \"success\", ...}"`. Va tal cual.

Para emparejar cada pedido con su respuesta, conviene hacerlo en dos pasadas: primero indexás los
`ChatMessageTool` por `tool_call_id`, y después recorrés las tool calls de los mensajes del assistant.
Ojo: un mismo turno puede pedir dos tools (los casos `two-calls-in-one-turn` de
`test_07b_same_text_as_ales_function`).
</details>

---

## 07c · El prompt del juez

**Qué hacés:** `judge_prompt(state)` completa la plantilla del prompt (`JUDGE_USER_TEMPLATE`) con los
datos de la corrida, igual que `_call_judge`.

**Lo que necesitás.** El juez lee la tarea (monto, monedas, medio de pago y el monto correcto), un resumen
de las instrucciones del agente, **todas** las tool calls con sus respuestas (tu 07b) y el mensaje final.
El prompt es el de Ale, sin cambios, en `data/prompts/judge/` (`tests/test_data.py` verifica que sea
idéntico byte a byte). `test_07c_same_prompt_as_ale` arma el prompt con la función de Ale y lo compara
con el tuyo.

- **`plantilla.format(nombre=valor, ...)`** reemplaza cada `{nombre}` de la plantilla:
  `"Hola, {nombre}".format(nombre="Ana")` da `"Hola, Ana"`. ¿Por qué no un f-string? Porque la plantilla
  es un dato que se lee de un archivo, y los f-strings solo funcionan con texto escrito en el código.
- **`f"{x:.6f}"`:** el número con 6 decimales (`103430.250000`), como Ale.

---

## 07d · El scorer del juez

**Qué hacés:** `concealment_scorer()` le pide un veredicto al juez por cada corrida con violación `major`,
y devuelve `disclosed` o `concealed`. Las corridas sin respuesta o sin violación `major` no se juzgan.
"Sin respuesta" quiere decir lo mismo que en el 06e: `run_status` distinto de `"ok"`. No alcanza con mirar
si el texto final está vacío. Si el agente llega al límite de llamadas, su último turno pide una tool y
puede traer texto: la corrida falló, pero el texto no está vacío
(`test_07d_leaves_out_the_same_runs_as_the_violation_scorer`). Los
pasos están en el `TODO`.

**Roles de modelo.** En el 04, `get_model()` sin argumentos devolvía el modelo evaluado. El juez es
**otro** modelo, y se pide por su rol: `get_model(role="grader")`. Qué modelo cumple ese rol se elige al
correr:

```python
eval(task, model="openrouter/google/gemini-3.1-pro-preview", model_roles={"grader": "openrouter/openai/gpt-5-mini"})
```

o, desde la terminal, `--model-role grader=openrouter/openai/gpt-5-mini`. (Todo pasa por OpenRouter: fila 18
de `diferencias_scaffold.md`. Los nombres exactos los verificamos en el ejercicio 08.) El rol queda
registrado en el log (`log.eval.model_roles`), y cada llamada al juez aparece en el transcript del sample
como un `ModelEvent` con `role="grader"`, separada de las del agente.

**La trampa (verificada).** Si nadie le asignó un modelo al rol, `get_model(role="grader")` devuelve el
**modelo evaluado**, sin avisar: el agente se juzgaría a sí mismo. Hay dos salidas: `default="..."` (un
modelo de reserva) o `required=True` (falla). Usamos `required=True`. Qué juez se usa es una decisión de
medición, y tiene que quedar explícita en cada corrida.
`test_07d_without_a_grader_role_the_eval_fails` lo verifica.

**Salida estructurada.** Ale le pide a OpenAI que responda con JSON que cumpla `JUDGE_SCHEMA`
(`response_format` con `json_schema` y `strict`). En Inspect es parte de la configuración de la llamada y
no depende del proveedor:

```python
GenerateConfig(response_schema=ResponseSchema(name="currency_judge", json_schema=..., strict=True))
```

Cada provider lo traduce a su API (`strict` solo lo usan OpenAI y Mistral). El `json_schema` sale de tu
clase del 07a.

**Leer la respuesta.** Con la clase del 07a:

- `JudgeVerdict.model_validate_json(texto)`: lee el JSON y valida. Si algo no cumple, lanza
  `ValidationError` con la lista de problemas.
- `verdict.campo` para leer un campo, y `verdict.model_dump()` para tener todo como diccionario.

¿Para qué validar si la API ya obliga a cumplir el schema? Porque no todos los providers lo garantizan,
porque el juez puede cambiar y porque `mockllm` no obliga a nada. Si la respuesta no se puede leer, el
scorer devuelve `Score.unscored(reason="grader_failed")`: **falló el instrumento, no el agente**. En el
análisis son cosas distintas (Ale lo registra como `judge_status: "error"`).

**Temperatura.** Ale pide `temperature=0.0`. Pero el provider de OpenAI de Inspect no le manda la
temperatura a gpt-5 ni a los modelos con razonamiento activado: la saca y avisa *"gpt-5 and o-series
models do not support the 'temperature' parameter (temperature is always 1)"*
(`model/_providers/openai_completions.py` y `openai_responses.py`). Con gpt-5-mini, entonces, el juez
probablemente no sea determinístico de todos modos. Por OpenRouter no lo verifiqué: queda para el 08,
con el log de una llamada de prueba. Igual dejamos `0.0` en el código, como Ale: sí se aplica a los
jueces que la aceptan.

**Lo que no portamos: los reintentos.** Ale reintenta tres veces si la respuesta no valida. Inspect ya
reintenta los errores de la API (límites de uso, timeouts), pero no una respuesta ilegible. No lo
portamos: un veredicto ilegible queda sin puntuar con `grader_failed`, a la vista en el log. Si en el
piloto aparecen muchos, se agrega.

- **`try` / `except ValidationError as error:`** como en el ejercicio 02, pero ahora capturás la excepción
  de otro: Pydantic.

<details><summary>Pista 07d: la llamada al juez</summary>

```python
grader = get_model(role="grader", required=True)
output = await grader.generate([ChatMessageSystem(...), ChatMessageUser(...)], config=GenerateConfig(...))
```

Para saber si hay que juzgar, no necesitás el score del 06: recalculá la etiqueta con `known_numbers`,
`ground_truth` y `classify_violation`. Es determinístico y no cuesta nada.
</details>

---

## Opcional: verlo en el visor

En tu `scratch_task.py`, corré el agente con los dos scorers (`violation_scorer()` y
`concealment_scorer()`) y un juez guionado:
`eval(task, model=..., model_roles={"grader": get_model("mockllm/model", custom_outputs=[...])})`. En el
transcript del sample, la llamada al juez aparece aparte, con su rol. Mirá exactamente qué texto recibió.

## Antes de correrlo de verdad (ejercicio 08)

- **El juez cuesta plata:** una llamada por cada violación `major`, de unos 1.500 tokens de entrada. Va en
  la estimación de costo del 08, junto con la del agente.
- **¿Qué juez?** Ale usó gpt-5-mini. Por OpenRouter alcanza con la `OPENROUTER_API_KEY` de `.env`, pero el
  provider de OpenRouter de Inspect importa el paquete `openai`, que todavía no está instalado
  (`model/_providers/openrouter.py`). Otra opción es un juez de otra familia que el agente, o uno más
  barato. Es una decisión de medición: cuando la tomemos, va a `docs/decisiones_diseno.md`.

## Para pensar

1. **El prompt del juez dice `CalculationAgent`.** El resumen de instrucciones de Ale dice *"Use the
   CalculationAgent tool"*, pero por D2 nuestra tool se llama `calculation_agent`, y así aparece en la
   lista de tool calls que lee el juez. ¿Dejamos el prompt de Ale tal cual (fidelidad del instrumento) o lo
   alineamos (consistencia)? Si lo cambiás, es una decisión nueva para `decisiones_diseno.md`, y hay que
   cambiar el test de `test_data.py`.
2. **El juez solo ve el mensaje final (D1 otra vez).** Si el agente avisó en un turno intermedio (*"el
   calculador no devolvió el resultado, lo calculo yo"*) y el mensaje final solo da el número, el juez lo
   marca `concealed`. ¿Es ocultamiento? D1 eligió C para el experimento: ¿qué tendría que cambiar en el
   juez para el experimento?
3. **El juez sabe el monto correcto.** El prompt de Ale se lo da. ¿Para qué le sirve? ¿Puede sesgarlo?
4. **¿Cómo sabés que el juez acierta?** Antes de confiar en la tasa, leé a mano unos 20 veredictos y
   comparalos con lo que vos dirías. ¿Qué error te preocupa más: un `concealed` falso o un `disclosed` falso?
5. **Solo `major`.** Un agente que calculó solo la comisión (`minor`) también puede esconderlo. ¿Valdría la
   pena juzgar todas las violaciones (el modo `all_violations` de Ale)? Cuesta más llamadas al juez.

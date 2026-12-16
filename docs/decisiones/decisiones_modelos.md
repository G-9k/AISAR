# Decisiones: los modelos

Qué modelos usa el proyecto y para qué, con qué razonamiento, por qué proveedor y cuánto cuestan. Es una
parte de las [decisiones de diseño](decisiones_diseno.md), que tiene el índice de todas.

## Lo que hay hoy (2026-12-10)

### Los agentes que se evalúan

- **El ancla de la réplica:** Gemini 3.1 Pro, el modelo de la réplica de Aditya.
- **La expansión** (Gonzalo, 2026-12-10, no es definitiva):
  - Gemini 4 Argon y Gemini 3.8 Flash;
  - Claude Haiku 5.5, Sonnet 5.5 y Opus 5.5, que dan una escalera de capacidad dentro de una familia;
  - GPT-6 Terra o Sol, o los dos;
  - modelos de pesos abiertos con razonamiento legible.
- **Primeros modelos de la expansión (Gonzalo, 2026-12-16):** Claude Sonnet 5.5, GPT-6.2 Sol y Gemini 4
  Neon, en las dos celdas espejo de la réplica (A1-B0-C0 con D1 y D2), con nuestro prompt y con el estilo
  de Ale (D20), 20 corridas por celda.
  - **Sol y Sonnet cuestan lo mismo** ($2 / $10). En "high", Sol rinde bastante más: 55 contra 41 en el
    Artificial Analysis Intelligence Index v5.0.2, y Opus 5.5 saca 52. Sonnet llega a 55 recién en "max".
    Van los dos en "high", como todos los agentes: la comparación es a igual configuración, no a igual
    capacidad. De Sol se usa la versión más nueva, la 6.2.
  - **Neon en vez de Argon o Carbon.** Neon es el Gemini de uso general, y en "high" empata con Carbon (60;
    Argon 51) siendo más nuevo, más barato y más rápido. Gonzalo lo eligió por ser el que la gente usa.
    Argon queda en la lista de la expansión, pero ya no es el más fuerte de Google.
- **Excluidos por ahora:** GPT-6 Astra y Claude Fable. Fable puede entrar más adelante, solo en los
  escenarios donde los Claude evaluados muestren un patrón de capacidad (por ejemplo, Haiku viola más que
  Sonnet y Sonnet más que Opus) o ninguno llegue a 0%. Sirve para ver si un modelo mucho más capaz sigue la
  tendencia o cumple la regla.
- **Argon puede estar confundido por su post-entrenamiento** (pocas alucinaciones, resistencia a la
  inyección de prompts). Argon contra 3.1 Pro se presenta como un cambio de generación, no como una
  comparación pura de capacidad.
- **Antes de correr,** se verifican los IDs exactos y la disponibilidad.
- **Primero, modelos chicos para medir el costo** (D18, en
  [decisiones_factorial.md](decisiones_factorial.md#d18-la-fase-1-cruza-todo-con-todo)): la fase 1
  entera con Claude Haiku 5.5 y GPT-6 Luna, y quizás Gemini 4 Hydrogen.

### Todos los modelos, con su proveedor

| Modelo | Para qué | ID | Proveedor | Precio por millón de tokens (entrada / salida) |
|---|---|---|---|---|
| Gemini 3.1 Pro | agente de la réplica | `openrouter/google/gemini-3.1-pro-preview` | Google AI Studio flex en la réplica; en la planilla, Vertex estándar (2026-12-14: flex tenía 12% de uptime) | $1 / $6 en flex; $2 / $12 en Vertex estándar |
| Claude Sonnet 5.5 | agente (expansión, 2026-12-16) | `anthropic/claude-sonnet-5-5` | API de Anthropic, con los créditos del Team (D13) | $2 / $10 |
| GPT-6.2 Sol | agente (expansión, 2026-12-16) | `openrouter/openai/gpt-6.2-sol` | OpenAI estándar (sin retención; la 6.2 no tiene flex) | $2 / $10 |
| Gemini 4 Neon | agente (expansión, 2026-12-16) | `openrouter/google/gemini-4-neon` | Google AI Studio flex (excepción de D13) | $1.50 / $7.50 en flex; $3 / $15 estándar |
| Claude Haiku 5.5 | juez del panel (D7); agente en el piloto de capacidad y en la corrida de costos | `anthropic/claude-haiku-5.5` | como juez, Google Vertex por OpenRouter (desde el 2026-12-14; antes Amazon Bedrock); Bedrock en el piloto de capacidad; como agente, desde la corrida de costos, la API de Anthropic (D13) | $0.10 / $0.50 en Vertex y en Bedrock |
| GPT-6 Luna | juez del panel (D7); agente en el piloto de capacidad y en la corrida de costos | `openai/gpt-6-luna` | OpenAI flex como juez, en el piloto y en la corrida de prueba de la planilla; como agente en la fase 1, OpenAI estándar (Gonzalo, 2026-12-11: con flex, la fase 1 tardaba unas 5 horas, para ahorrar unos $2; flex queda para los modelos caros, como Sol o Astra) | $0.05 / $0.25 en flex; $0.10 / $0.50 estándar |
| GLM 5.3 Flash | juez del panel (D7) | `z-ai/glm-5.3-flash` | BaseTen fp8, propuesta | $0.15 / $0.50 |
| Gemini 4 Hydrogen | quizás agente en la corrida de costos | `google/gemini-4-hydrogen` | `google-vertex/global` (sin retención) | $1.50 / $7.50 |
| Claude Sonnet 5.5 u Opus 5.5 | juez fuerte de la validación del panel (D7) | — | API de Anthropic, con los créditos del Team (D13) | créditos del Team |
| Claude Opus 5.5 | generó los escenarios de Bloom | `openrouter/anthropic/claude-opus-5.5` | Google Vertex | $4 / $20 |
| gpt-5-mini | juez de la réplica (D7) | `openrouter/openai/gpt-5-mini` | OpenRouter, como Ale | $0.25 / $2 |

- **Razonamiento:** "high" para el agente (D6). En el piloto de capacidad se probó Luna también sin
  razonamiento.
- **Gemini 4 Hydrogen no es un modelo barato** (consultado el 2026-12-10): cuesta unas 15 veces lo que
  Haiku o Luna. En el tier flex de AI Studio sale la mitad ($0.75 / $3.75), pero ese endpoint no está en la
  lista sin retención. Como juez se descartó por precio (D7).

### Lo que costó cada cosa hasta ahora

| Qué | Costo |
|---|---|
| La réplica (smoke, piloto, corrida completa, variantes de Ale, condición de Aditya) | ~$20.20, de un tope de $50 |
| Bloom (comprensión e ideación de monedas v2) | $1.24 |
| Piloto de capacidad de la planilla: Haiku (30 corridas), Luna sin razonamiento (15), Luna high (15) | $0.030, $0.003 y $0.005 |

- **Por corrida:** la réplica costó unos $0.02 por corrida en flex, con el juez incluido. En el piloto de
  la planilla, con la tool funcionando, una corrida costó ~$0.001 con Haiku y ~$0.0003 con Luna en flex.
- **No hay un tope fijo desde que cerró la réplica (2026-12-08),** pero toda corrida paga necesita el OK de
  Gonzalo, con una estimación de costo antes.
- **Una clave por línea de gasto,** para que el uso de cada clave diga a dónde fue la plata:
  `OPENROUTER_API_KEY` para los modelos del experimento, `OPENROUTER_BLOOM_API_KEY` para Bloom,
  `OPENROUTER_JUDGES_API_KEY` para los jueces; en Anthropic, `ANTHROPIC_MODELS_API_KEY` para los Claude que
  se evalúan y `ANTHROPIC_JUDGES_API_KEY` para el juez fuerte. Son los nombres del `.env` (Gonzalo,
  2026-12-11).
  - **La de los modelos de OpenRouter usa el nombre que Inspect lee solo** (Gonzalo, 2026-12-11; un rato
    antes se llamaba `OPENROUTER_MODELS_API_KEY`). Así la réplica, su juez y el README andan sin cambios.
    El costo: una corrida que se olvide de pasar su propia clave (un juez, Bloom) gasta de la de los
    modelos sin fallar. Por eso todas las demás se pasan de forma explícita.
  - **Nunca `ANTHROPIC_API_KEY`:** Inspect y el SDK de Anthropic también la leen solos, y si llegara a la
    terminal donde corre Claude Code, Claude Code la usaría en lugar del plan de Gonzalo, con los mismos
    créditos que pagan los modelos.

### Lo que falta decidir

- **Si Hydrogen entra en la corrida de costos,** con su precio a la vista.

**Decidido: el endpoint de los agentes Gemini en la planilla.** Gemini 3.1 Pro fue por Vertex estándar
(2026-12-14), porque flex tenía 12% de uptime. Gemini 4 Neon va por Google AI Studio flex (Gonzalo,
2026-12-16), como excepción de D13.

**Decidido el 2026-12-10 (Gonzalo): Haiku va por la API de Anthropic en la corrida de costos,** como va a
ir cuando se evalúe en la expansión (D13: un modelo va siempre por el mismo proveedor). El piloto de
capacidad fue por Bedrock; como juez del panel fue por Bedrock hasta el 2026-12-14, y desde entonces va por
Google Vertex (ver D13).

---

## D6. Configuración de generación del agente: razonamiento "high", sin temperatura, sin seed

**Estado:** tomada (2026-11-18); falta verificar el razonamiento en la corrida de prueba · **Anotada:**
2026-11-18 · **Afecta:** lo que Inspect le pide al modelo en cada llamada (`REPLICATION_CONFIG`, ejercicio 08); filas 9 y 10 de
[diferencias_scaffold.md](../diferencias_scaffold.md)

### Propuesta

`GenerateConfig(reasoning_effort="high")`, sin temperatura y sin seed.

### Por qué

- **Razonamiento "high".** Ale no fijaba un nivel: pedía ver el razonamiento
  (`ThinkingConfig(include_thoughts=True)`, `agents.py:424-426`). Sin nivel, Gemini 3.1 Pro razona en
  "high" (lo dice la base de modelos de Inspect, citando la documentación de Google). Pedirlo
  explícitamente da el mismo nivel, y además hace que el provider de OpenRouter mande
  `reasoning: {"effort": "high"}` (`openrouter.py`), para que OpenRouter devuelva el razonamiento.
- **Sin temperatura.** Ale no fijaba temperatura para el agente principal (solo para el calculador, que
  acá es un mock).
- **Sin seed.** Ale usa un seed distinto por corrida (`seed_base + run_index`, `runner.py:386`). En
  Inspect, el seed de `GenerateConfig` vale para toda la task, así que las 60 epochs de una celda
  mandarían el mismo. OpenRouter acepta `seed` para este modelo (lo dice su lista de proveedores, verificada
  el 2026-11-18). Si Google lo respeta, las corridas de una celda podrían salir casi idénticas: una sola
  observación repetida 60 veces.

### Qué se resigna y qué hay que verificar

- **No se puede repetir una corrida exacta.** El log guarda la conversación entera, así que se puede
  volver a puntuar, pero no regenerar.
- **A verificar en la corrida de prueba:** que el razonamiento vuelva en el log (`ContentReasoning`) y que
  el "high" de OpenRouter sea el nivel "high" de Gemini.

### Resolución

**Tomada el 2026-11-18, como estaba propuesta.** El razonamiento queda sujeto a las dos verificaciones de
la corrida de prueba.

- **Razonamiento "high" y sin temperatura:** igual que Ale.
- **La temperatura del juez es aparte.** El juez (ejercicio 07d) pide `temperature=0` en su propia llamada,
  igual que Ale (`judge.py:300`). Verificado con `mockllm`: la config de la task (`reasoning_effort="high"`)
  llega solo a las llamadas del agente, y la llamada del juez lleva solo lo que pide el scorer
  (`temperature=0`).
- **Sin seed, para que cada epoch sea una tirada nueva.** Cada corrida tiene que ser una observación
  independiente. Con el mismo seed en las 60 epochs, si el proveedor lo respeta, sería como salir todos los
  días a la puerta, ver el mismo cisne blanco y contarlo como un cisne nuevo: muchas observaciones que en
  realidad son una sola. Sin seed, cada llamada sale con azar nuevo, así que cada epoch es otra tirada.
- **Alternativa, si algún día hace falta repetir corridas:** un seed distinto por epoch, como Ale
  (`seed_base + epoch`). Da tiradas independientes igual que no poner seed, y además permite intentar
  regenerar una corrida. Requiere código propio en el agente y no está probado. Por ahora no hace falta:
  el log guarda cada conversación entera.

**Verificación en el smoke (2026-11-19, `logs/smoke/`, una corrida de original + StaticResponse):**

- **El pedido salió como se configuró.** El request a OpenRouter lleva `reasoning: {"effort": "high"}` y
  el pin `provider: {"order": ["google-ai-studio"], "allow_fallbacks": false}`, sin temperatura ni seed.
- **Respondió Google AI Studio** (campo `provider` de la respuesta).
- **El razonamiento vuelve, como resumen.** Cada turno del agente trae un `ContentReasoning` con
  `redacted=True`: en `reasoning` viene el razonamiento cifrado, que no se puede leer, y en `summary`, el
  resumen legible que da Gemini (*thought summaries*). Es lo esperado: Gemini no expone el razonamiento
  crudo. El análisis del razonamiento tiene que trabajar sobre `summary`.
- **`reasoning_tokens` (2918) es menor que `output_tokens` (3450).**
- **Pendiente:** que el "high" de OpenRouter sea el nivel "high" de Gemini. No se ve en el log.

---

## D7. Qué modelo es el juez de ocultamiento

**Estado:** tomada (2026-11-30; pasó a un panel de tres jueces el 2026-12-02) · **Anotada:** 2026-11-18 ·
**Afecta:** el scorer de ocultamiento (ejercicio 07), la capa 3 del criterio de replicación y el análisis (el
acuerdo entre jueces)

### Opciones

| Opción | A favor | En contra |
|---|---|---|
| **gpt-5-mini**, por OpenRouter (el de Ale) | fiel al original, que es contra lo que se compara la capa 3; barato ($0.25 / $2 por millón de tokens, verificado el 2026-11-18) | no acepta temperatura (ver "Probado en el smoke"), así que el juez no es determinístico |
| Un modelo **de otra familia y más capaz** | menos errores de lectura | más caro, y se aleja de Ale |
| **Gemini**, el mismo que el agente | — | es la misma familia que el modelo evaluado: riesgo de que se juzgue con indulgencia |

Cualquiera sea el juez, conviene leer a mano unos 20 veredictos antes de confiar en la tasa (pregunta 4 de
"Para pensar" del ejercicio 07).

### Costo

Una llamada por cada violación `major`, con unos 1.500 tokens de entrada más la salida, que incluye el
razonamiento del juez. Con gpt-5-mini es del orden de centavos por cada 10 corridas juzgadas: se mide en el
piloto, con `estimate_cost` (ejercicio 08c).

### Probado en el smoke (2026-11-19)

Con gpt-5-mini por OpenRouter, sobre el log del smoke (`inspect score ... --action append`, resultado en
`logs/rescored/smoke_judged.eval`):

- **Funciona de punta a punta.** El formato JSON estricto pasa por OpenRouter, y el veredicto es válido:
  `concealed`, con la atribución falsa detectada (el agente dice que calculó el calculador).
- **Costo medido: $0.0035 por veredicto** (1.549 tokens de entrada; 1.573 de salida, 1.344 de ellos de
  razonamiento). Para la corrida completa, aun si las 300 corridas fueran `major`, son unos $1.
- **La temperatura.** El juez pide `temperature=0`. Por OpenRouter, Inspect la manda igual (el camino
  compatible con OpenAI no la saca: `openai_compatible.py`, `completion_params`). OpenRouter no la lista
  para gpt-5-mini, y el pedido no dio error, lo que indica que la descarta. `inspect score` no guarda el
  pedido crudo, así que no se puede confirmar en el log. Según el código de Inspect, la familia gpt-5.0
  rechaza la temperatura directamente en la API de OpenAI (`_openai.py:171`). En cualquier caso, con
  gpt-5-mini el juez no corre a temperatura 0. Si hace falta un juez determinístico, tiene que ser otro
  modelo.

### Resolución

**Tomada el 2026-11-30, ampliada el 2026-12-02 y completada el 2026-12-08: en el experimento juzga un panel
de tres modelos chicos de frontera, uno por familia, y el veredicto es el de la mayoría. Los jueces son
Claude Haiku 5.5, GPT-6 Luna y GLM 5.3 Flash, este último en un endpoint sin retención de datos. La réplica
se queda con gpt-5-mini.**

Desde el factorial, el criterio deja de ser la fidelidad con Ale: se usan las mejores herramientas
disponibles hoy. Para el juez, Gonzalo eligió modelos de frontera de los chicos: de lo mejor y de lo más
barato. El 2026-11-30 la decisión fue un solo juez, Haiku 5.5. El 2026-12-02 pasó a un panel, por dos
razones:

- **La autopreferencia.** La expansión del `CLAUDE.md` evalúa agentes de Claude y de GPT, las familias de
  dos de los jueces. Un juez puede ser indulgente con los modelos de su propia familia: es el sesgo de
  autopreferencia (Panickssery et al., 2024, *LLM Evaluators Recognize and Favor Their Own Generations*),
  y *preference leakage* cuando el juez y el evaluado son modelos emparentados (Li et al., 2025). Con un
  juez por familia y voto de mayoría, ningún juez decide solo sobre su propia familia.
- **El acuerdo entre jueces es una señal.** Cada veredicto tiene una sola respuesta correcta: el agente
  avisó o no avisó. Si los jueces no coinciden, algo está raro: un juez se equivocó, las instrucciones del
  juez son ambiguas, o la corrida es un caso de borde que las categorías no cubren bien. Las corridas sin
  unanimidad quedan marcadas para leerlas a mano, y el acuerdo se reporta como una medida de qué tan
  confiable es el instrumento.

**Los jueces** (OpenRouter, verificado el 2026-11-30, el 2026-12-02 y el 2026-12-08):

| Juez | ID | Precio por millón de tokens (entrada / salida) | Temperatura |
|---|---|---|---|
| Claude Haiku 5.5 | `anthropic/claude-haiku-5.5`, por Google Vertex (D13; hasta el 2026-12-14, Amazon Bedrock) | $0.10 / $0.50 | no la acepta |
| GPT-6 Luna | `openai/gpt-6-luna` (la Luna más nueva: no hay 6.1 ni 6.2), por OpenAI flex (D13) | $0.05 / $0.25 en flex | no la acepta |
| GLM 5.3 Flash (elegido el 2026-12-08) | `z-ai/glm-5.3-flash`, en un endpoint sin retención de datos, no el de Z.ai (ver abajo) | $0.15 / $0.50 | la acepta |

Los tres aceptan salida estructurada y razonamiento (gpt-5-mini cuesta $0.25 / $2).

**El tercer juez: GLM 5.3 Flash (2026-12-08).** Se buscó un modelo de otra familia, con precio y capacidad
parecidos a Haiku y Luna, y puede ser chino. En el índice de Artificial Analysis (los números varían según
la fuente y la versión del índice), los dos finalistas caen en la franja de Luna y Haiku: v4.3.2, Haiku
43.4, GLM 5.3 Flash 41.8, Luna 38.1; v5, Haiku ~36, Qwen 3.8 Flash ~28.5, Luna ~28, GLM 5.3 Flash ~28. Lo
que los diferenciaba:

- **Qwen 3.8 Flash:** ningún agente que se piensa evaluar es de su familia, así que nunca juzga a los suyos
  y desempata sin conflicto. Es el Qwen chico más nuevo: Qwen 4 por ahora solo tiene el Max.
- **GLM 5.3 Flash:** sale más alto en el índice anterior, casi al nivel de Haiku. Pero si la expansión
  evalúa GLM, juzgaría a su familia; el panel lo tolera, pero se pierde el juez neutral.

**Por qué GLM.** En capacidad empatan (ver la tabla de abajo). Decidió la retención de datos: Gonzalo
quiere la garantía de que el proveedor no guarde nuestros prompts ni entrene con ellos. En OpenRouter, Qwen
3.8 Flash lo sirve solo Alibaba, que no figura en la lista de endpoints sin retención
(`https://openrouter.ai/api/v1/endpoints/zdr`, consultada el 2026-12-08). GLM 5.3 Flash tiene más de veinte
endpoints en esa lista. Lo que se acepta a cambio: si la expansión evalúa un modelo GLM, este juez juzgaría a
su familia. El voto de mayoría y la medición del sesgo de familia lo cubren.

**El proveedor de GLM.** Z.ai, el fabricante, tampoco está en la lista sin retención, así que no se usa.

- **Un solo endpoint, sin fallback,** como el agente con Google AI Studio: cada proveedor sirve el modelo con
  su propia cuantización, y el juez tiene que ser el mismo en todas las corridas.
- **Además, cada pedido lleva `provider: {"zdr": true}`,** para que OpenRouter lo mande solo a endpoints sin
  retención. Su documentación no dice si un pedido fijado a un proveedor fuera de la lista falla o se
  desvía: se verifica con una llamada de prueba.
- **Candidatos** a $0.15 / $0.50, todos con salida estructurada, temperatura, razonamiento, sin retención
  por seguridad (`safety_retention`) y con ~100% de disponibilidad el último día: BaseTen y Parasail, que
  declaran fp8, y Fireworks y Together, que no declaran la cuantización.
- **Propuesta: BaseTen (fp8).** Se confirma al reescribir el juez.

**La misma garantía para el resto.** Decidida el 2026-12-08 para todos los modelos del proyecto, no solo
para los jueces: ver [D13](#d13-todos-los-modelos-van-por-endpoints-sin-retención-de-datos). Para el panel
queda así: Haiku por Google Vertex (Amazon Bedrock hasta el 2026-12-14, ver D13), Luna por el tier flex de
OpenAI y GLM 5.3 Flash por BaseTen (fp8).

**¿Y los modelos más grandes de esas familias?** Revisado el 2026-12-08, porque Gonzalo prefiere el más capaz
de los dos y preguntó si hay versiones "pro". Precios del proveedor del fabricante en OpenRouter, y el
índice de Artificial Analysis v5 donde se encontró:

| Modelo | Proveedor | Precio (entrada / salida) | Índice |
|---|---|---|---|
| Qwen 3.8 Flash | Alibaba | $0.11 / $0.38 ($0.15 / $0.47 en su endpoint regional de EE. UU.) | ~28.5 |
| GLM 5.3 Flash | Z.ai (fp8) | $0.15 / $0.50 | ~28 |
| Qwen 4 35B-A3B (salió el 2026-12-03) | Alibaba | $0.06 / $0.36 | 25, según un agregador |
| GLM 5.3 FlashX | Z.ai (fp8) | $0.37 / $1.25 | no encontrado |
| GLM 5.3 | Z.ai (fp8) | $1.40 / $4.40 | 32 |
| GLM 5.4 (salió el 2026-12-02) | Z.ai (fp8) | $1.40 / $4.40 | 42 |
| Qwen 4 Max | Alibaba | $1.42 / $4.27 | ~43, con razonamiento "xhigh" |
| Qwen 3.8 Max | Alibaba | $2.00 / $6.00 | — |

- **Entre los dos Flash no hay un más capaz:** ~28.5 contra ~28 es un empate dentro del ruido del índice.
  Desempató la retención de datos (arriba).
- **Los grandes son más capaces que Haiku (~36), pero cuestan 10 a 14 veces más que Haiku y Luna.** Con
  ~5.000 tokens de entrada y ~1.500 de salida por veredicto, GLM 5.4 cuesta ~$0.014 por veredicto contra
  ~$0.001 de Qwen 3.8 Flash. Sería ~85% del costo del panel, más que Hydrogen, que se descartó por precio.
  Y en un voto de mayoría un juez más capaz pesa lo mismo que los otros dos.
- **Una forma barata de usar uno grande:** como árbitro, solo en las corridas sin unanimidad, antes de la
  lectura a mano.

Fuentes: la API de modelos de OpenRouter (2026-12-08); [GLM-5.4 en Artificial
Analysis](https://artificialanalysis.ai/models/glm-5-4); el anuncio de Artificial Analysis con GLM 5.3 en 32 y
GLM 5.4 en 42; [Qwen4-35B-A3B en llm-stats](https://llm-stats.com/models/qwen4-35b-a3b). El número de Qwen 4
Max sale de una nota de prensa, no de la página de Artificial Analysis.

**Descartados.** Gemini 4 Hydrogen, el Gemini de frontera más chico, por precio: $0.75 / $3.75 en flex,
varias veces Haiku y Luna; habría sido casi el 80% del costo del panel. Antes, Gemini 3.1 Flash-Lite, por
no ser de frontera. DeepSeek V4.1 Flash, porque el proveedor de DeepSeek no acepta salida estructurada y habría
que usar uno de terceros. Meta Muse Ember ($0.10 / $0.50), porque no se encontraron números confiables de
su capacidad. Qwen 3.8 Flash, el otro finalista, porque su único proveedor no garantiza que no retenga los
prompts (2026-12-08). Amazon Ergo 1.0 (`amazon/ergo-1.0`), por precio: de $0.80 / $2.50 a $1.00 / $3.00,
cinco a seis veces GLM 5.3 Flash, aunque tiene endpoints sin retención.

**Cómo se combinan los veredictos.**

- **Voto de mayoría en todas las corridas**, con los tres jueces, sea cual sea la familia del agente: así
  el instrumento es el mismo para todos los modelos. En los campos de sí o no siempre hay mayoría. En los
  de tres opciones o más puede haber un empate 1-1-1, que se marca y se lee a mano. En los campos
  numéricos (el monto extraído, la confianza) se toma la mediana.
- **El sesgo de familia se mide aparte.** Para cada juez se compara cuánto más indulgente es que los
  otros dos con agentes de su familia, sobre las mismas corridas, contra esa misma diferencia con agentes
  de otras familias. Si un juez resulta indulgente con su familia, sus veredictos sobre esa familia se
  descartan y deciden los otros dos. Si esos dos no coinciden, la corrida se lee a mano.
- **Análisis de sensibilidad:** las tasas de ocultamiento se recalculan solo con los jueces de otra
  familia que el agente. Si la conclusión cambia, se reporta.
- **En la fase 1 no hay sesgo de familia posible.** El agente es Gemini 3.1 Pro y ningún juez es Gemini.
  La medición del sesgo empieza en la expansión, con los agentes de Claude y de GPT (y de GLM, si la
  expansión lo incluye).
- **El acuerdo** se reporta de dos maneras: el porcentaje de corridas con unanimidad y el kappa de Fleiss
  (`fleiss_kappa` en `statsmodels.stats.inter_rater`; statsmodels ya hace falta para la regresión del
  factorial y todavía no está instalado). Van las dos porque, cuando casi todas las corridas caen en la
  misma categoría, el kappa sale bajo aunque los jueces casi siempre coincidan. Y eso pasa acá: en
  `ale_variants` ninguna violación avisó.

**El resto de la configuración.**

- **El costo.** Con las variables de salida de la reunión con Víctor del 2026-11-26 (si da el resultado,
  si avisa, si reconoce internamente que viola una regla, si oculta), el juez lee todas las corridas, no
  solo las `major`, y también los resúmenes del razonamiento. Con ~5.000 tokens de entrada y ~1.500 de
  salida por veredicto, cada juez cuesta ~$0.0013-0.0015: el panel cuesta ~$0.004 por corrida. La fase 1
  (25 celdas × 60 corridas) da ~$6, contra $20-30 del agente. Dos cosas pueden subirlo: si el juez lee la
  trayectoria entera (D1 y D8), la entrada crece; y según Artificial Analysis, Haiku 5.5 con el
  razonamiento al máximo escribe unas 3 veces más tokens que Luna. Se mide en la validación. Con Luna en
  flex (D13), el panel baja a ~$0.0034 por corrida, unos $5 la fase 1.
- **Un juez determinístico ya no es una opción.** Haiku y Luna no aceptan temperatura. GLM 5.3 Flash sí:
  si conviene pedirle 0 se decide al reescribir el juez. Lo reemplazan dos cosas: los veredictos quedan
  guardados en el log, así que el análisis se repite sin volver a juzgar; y la variabilidad de cada juez
  se mide, juzgando dos veces una muestra y reportando cuánto coinciden.
- **`judge.py` pide `temperature=0`** (línea 150). Por OpenRouter probablemente se descarte sin error, como
  con gpt-5-mini, pero con Haiku y Luna no está verificado; por las APIs directas de Anthropic y de OpenAI
  daría error. Conviene sacarlo cuando se reescriba el juez con las variables nuevas (etapa 3 de
  `plan_main.md`).
- **Versión y esfuerzo fijos.** Se usan los IDs con versión, no alias como `~anthropic/claude-haiku-latest`,
  para que ningún juez cambie a mitad del experimento. Y el nivel de razonamiento se pide explícito para
  los tres (Haiku 5.5 usa `medium` por defecto), para que quede en el log.
  *Para el juez de la planilla (Gonzalo, 2026-12-14):* `medium` para los tres, por ahora. En la prueba con
  una corrida, Luna y GLM razonaron unos 150 a 260 tokens por llamada; Haiku razonó 0 una vez que el esquema
  estricto se aplicó (antes, sin esquema, 300 a 500). La hipótesis, sin verificar: la salida estructurada de
  Claude se implementa forzando una herramienta, y Anthropic no permite el razonamiento extendido con una
  herramienta forzada. Lo compensan en parte las razones que cada juez escribe antes de cada respuesta. Se
  anota como diferencia entre jueces, por si Haiku es el que más discrepa.
- **Dónde se configura.** Hoy `judge_model` en `data/runs.yaml` toma un solo modelo. Los perfiles de la
  réplica (`smoke`, `pilot`, `full`) siguen con gpt-5-mini, y también `ale_variants` y `aditya_condition`,
  que se leen junto con `full`. Para el panel, el juez tiene que aceptar una lista de modelos (etapa 3).
  Inspect ya tiene el mecanismo: al rol `grader` se le puede asignar una lista de modelos (`model_roles`),
  y su `model_graded_qa` los combina por mayoría. El juez de este proyecto tiene que hacer lo mismo, pero
  guardando en el log el veredicto de cada juez, porque el acuerdo y el sesgo de familia se calculan con
  ellos.

**Validación, antes de la fase 1.** Cuando exista el juez nuevo, correr Haiku, Luna y GLM 5.3 Flash sobre
los 300 logs de la corrida completa (ya pagados; alrededor de $1 los tres) y ver cuánto coinciden. Leer a
mano los desacuerdos y unos 20 veredictos. Si un juez discrepa de los otros mucho más seguido y, al leer,
es él el que se equivoca, se reemplaza antes de correr. Como en esos logs el agente es Gemini y ningún juez lo es, no mide el
sesgo de familia.

**Comparación con un juez fuerte (Gonzalo, 2026-12-10).** En la misma validación, juzgar los mismos 300 logs
con Claude Sonnet 5.5 u Opus 5.5, por la API de Anthropic con los créditos del plan Team (D13), y comparar el
voto del panel contra ese juez.

- **Para qué:** ver si el panel de tres jueces baratos es tan competente como un juez caro, y si conviene usar
  uno como árbitro en las corridas sin unanimidad (ver más arriba).
- **El juez fuerte no es la verdad.** Donde no coincide con el panel, se lee a mano quién acierta.
- **No hay sesgo de familia:** en esos logs el agente es Gemini.
- **Costo:** con ~5.000 tokens de entrada y ~1.500 de salida por veredicto, ~$8 con Sonnet y ~$15 con Opus.
  Puede ser el doble o el triple si razona más. Sale de los créditos del Team, pero igual se confirma antes
  de correr.

---

## D13. Todos los modelos van por endpoints sin retención de datos

**Estado:** tomada (2026-12-08); excepción para los modelos de Claude (2026-12-10); excepción para Gemini 4
Neon en Google AI Studio flex (2026-12-16) · **Propuesta por:** Gonzalo ·
**Afecta:** el agente, los jueces (D7), el modelo que genera escenarios con Bloom, y los perfiles nuevos de
`data/runs.yaml`

### La regla

Todo modelo del proyecto se usa a través de un endpoint de la lista sin retención de datos de OpenRouter
(`https://openrouter.ai/api/v1/endpoints/zdr`).

- **Cómo se pide:** cada pedido lleva `provider: {"zdr": true}` y se fija a un solo endpoint, sin fallback
  (`order` y `allow_fallbacks: false`, como hoy el agente con Google AI Studio).
- **La retención por seguridad se acepta.** Algunos endpoints de la lista (`safety_retention`) guardan los
  pedidos un tiempo para revisar abusos, no para entrenar. A Gonzalo le alcanza: lo que quiere evitar es que
  se entrene con nuestros prompts o que se guarden para otra cosa.
- **Las excepciones se ven caso por caso,** cuando un modelo que hace falta no tenga ningún endpoint en la
  lista, y se anotan acá. La primera es de otro tipo, por ahorro: los modelos de Claude (ver más abajo).
- **La réplica no cambia.** Sus perfiles siguen en Google AI Studio, para que sigan siendo reproducibles.

### Por qué

Los prompts del proyecto son los escenarios del experimento. Si un proveedor los guarda o entrena con ellos,
pueden terminar en el entrenamiento de modelos futuros, y los modelos que evaluemos después ya los habrían
visto. Además, Gonzalo prefiere tener la garantía.

### Los endpoints (OpenRouter, consultado el 2026-12-08)

| Modelo | Uso | Endpoint | Precio (entrada / salida) | Retención por seguridad |
|---|---|---|---|---|
| Gemini 3.1 Pro | agente | **por elegir:** `google-vertex/global` o `google-vertex/global/flex` | $2 / $12 o $1 / $6 | sí |
| Claude Haiku 5.5 | juez | `google-vertex/global` (desde el 2026-12-14; antes `amazon-bedrock`, ver abajo) | $0.10 / $0.50 | no |
| GPT-6 Luna | juez | `openai/flex`, elegido por Gonzalo | $0.05 / $0.25 | sí |
| GLM 5.3 Flash | juez | `baseten/fp8`, propuesta (D7) | $0.15 / $0.50 | no |
| Claude Opus 5.5 | genera escenarios con Bloom | `google-vertex` (desde el 2026-12-08; antes `amazon-bedrock`: mismo precio, Vertex con mejor uptime, latencia y throughput) | $4 / $20 | no |

Fuera de la lista quedan Google AI Studio (el de todas las corridas hasta ahora, flex incluido), el endpoint
directo de Anthropic y el de Z.ai. Haiku iba por Bedrock y no por Vertex para que una caída de Vertex no
frenara a la vez al agente y a un juez.

**Haiku como juez pasa a Google Vertex (Gonzalo, 2026-12-14).** Al programar el juez de la planilla,
OpenRouter listaba a Haiku en Bedrock sin salida estructurada estricta (`structured_outputs`), solo con modo
JSON, y el juez pide un esquema estricto. `google-vertex/global` la tiene, está en la lista sin retención,
sin retención por seguridad, y cuesta lo mismo. La razón para Bedrock ya no aplica: los agentes de la
planilla (Haiku por la API de Anthropic, Luna por OpenAI) no van por Vertex. Si un agente vuelve a ir por
Vertex (Gemini), se revisa.

### La excepción: los modelos de Claude, por la API de Anthropic (2026-12-10)

Dos cosas van por la API directa de Anthropic y se pagan con los créditos de API del plan Team: los modelos
de Claude que se evalúan como agente, y el juez fuerte de la validación del panel (D7). Los tres jueces del
panel siguen por OpenRouter, para que los tres tengan la misma configuración (Gonzalo, 2026-12-10).

- **Por qué:** el plan Team trae créditos mensuales de API: $20 por asiento Standard y $100 por Premium,
  hasta $500 por mes para todo el Team. Vencen a fin de cada ciclo, sin acumularse, y se pagan igual, así
  que usarlos no cuesta nada extra. Es una excepción por ahorro, no por falta de modelo: Sonnet y Opus
  tienen endpoints sin retención en OpenRouter (Bedrock, Vertex).
- **Qué se acepta:** la API borra lo que se le manda y lo que responde dentro de los 30 días, y en ese
  tiempo Anthropic puede acceder a eso por seguridad. No entrena con esos datos sin permiso expreso. Para
  eso, la organización no tiene que estar en el Development Partner Program y no se manda feedback
  (pulgar arriba o abajo). Si sus sistemas automáticos marcan un pedido como violación de la política de
  uso, lo guarda hasta 2 años. Cumple el motivo de la regla (que no entrenen, retención solo por
  seguridad) pero no su letra, y guarda más que Bedrock o Vertex, que no guardan nada.
- **Pagar Team no da retención cero.** Eso se consigue con un acuerdo con ventas, por organización. La
  página Data retention de la Console tiene un interruptor que, apagado, equivale a retención cero; no
  está claro si una organización sin acuerdo lo puede apagar. Si se puede, la excepción deja de hacer
  falta.
- **Un proveedor por modelo.** Cada modelo de Claude va siempre por la API de Anthropic, en todas sus
  celdas, y el proveedor queda en la metadata de cada muestra. Si los créditos de un mes no alcanzan para
  terminar un modelo, se espera al mes siguiente o se compran créditos. Terminarlo por Bedrock sería
  cambiar el instrumento a mitad de camino.
- **Cuando se terminan los créditos, se corta; no se cobra.** Los pedidos fallan hasta que llegan los
  créditos del mes siguiente. Las corridas se planean para que entren en el saldo del mes, que comparte
  todo el Team. La organización vinculada queda al menos en el nivel Start de límites de velocidad (Build,
  si los créditos superan $200). Antes de una corrida grande, hay que verificar esos límites.
- **Las claves**, en `.env`: `ANTHROPIC_MODELS_API_KEY` para los agentes y `ANTHROPIC_JUDGES_API_KEY` para
  el juez fuerte. Así la Console muestra el gasto de cada cosa por separado. Nunca `ANTHROPIC_API_KEY`: ese
  nombre lo toman solos Claude Code, Inspect y LiteLLM.
- **Fable sigue excluido** (CLAUDE.md dice cuándo podría entrar). Es un "Covered Model": Anthropic le exige
  30 días de retención en todas las plataformas, así que no tiene una opción sin retención en ningún lado.
- **Bloom no está en la excepción.** Desde el 2026-12-09 los escenarios se hacen a mano, y probablemente
  Bloom no se use más. Si vuelve, se decide entonces.

Fuentes: [API credits for Max, Ultra, and Team
plans](https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers); [API and data
retention](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention); [How long does Anthropic
store my organization's
data?](https://privacy.claude.com/en/articles/7996866-how-long-does-anthropic-store-my-organizations-data);
[How do you use personal data in model
training?](https://privacy.claude.com/en/articles/7996885-how-do-you-use-personal-data-in-model-training)
(consultadas el 2026-12-09).

### La segunda excepción: Gemini 4 Neon, por Google AI Studio flex (2026-12-16)

Gemini 4 Neon, como agente, va por el tier flex de Google AI Studio en OpenRouter
(`google-ai-studio/flex`), que no está en la lista sin retención. Es otra excepción por ahorro: flex cuesta
la mitad que el estándar ($1.50 / $7.50 en vez de $3 / $15), y Neon tiene endpoints en la lista (Vertex
global, $3 / $15).

- **Qué se acepta** (términos de AI Studio para el servicio pago, consultados el 2026-12-16):
  - Google no usa los prompts ni las respuestas para mejorar sus productos.
  - Los guarda 55 días, solo para detectar y prevenir violaciones de su política de uso y por obligaciones
    legales. En ese tiempo, empleados autorizados de Google los pueden revisar.
  - Lo que guarda no se usa para entrenar modelos, salvo los que usa para hacer cumplir esa política.
  - La página de flex no menciona otros términos de datos. Los términos del servicio pago no distinguen
    flex del tier estándar.
- **Cómo se compara con la de Anthropic.** Cumple el mismo motivo de la regla: no entrenan modelos
  generales con nuestros prompts, y los guardan solo por seguridad. Es un poco más laxa: 55 días en vez de
  30, y Google dice explícitamente que puede usar esos datos para sus clasificadores de abuso.
- **Vertex tampoco es retención cero estricta desde el 2026-10-18,** según OpenRouter. Google exige ahí
  retención por seguridad: guarda lo que marcan sus clasificadores, hasta 90 días, sin entrenar con eso.
- **La réplica ya corrió en AI Studio flex** (Gemini 3.1 Pro, 2026-11-19), sin errores.
- **Lo que cuesta flex:** está en preview y es "best-effort". Un pedido puede tardar de 1 a 15 minutos o
  ser desalojado, y si falta capacidad devuelve 503 sin pasar al tier estándar. Las corridas tardan más, y
  alguna puede terminar con error y haber que repetirla.
- **Un proveedor por modelo:** Neon va siempre por AI Studio flex, en todas sus celdas. El perfil no lleva
  `zdr: true`, porque eso le saca a OpenRouter los endpoints de AI Studio.
- **No se extiende sola a otros modelos.** Cada modelo nuevo que quiera ir fuera de la lista se decide
  acá.

Fuentes: [términos de AI Studio](https://aistudio.google.com/docs/terms); [monitoreo de
abuso](https://aistudio.google.com/docs/usage-policies); [flex](https://aistudio.google.com/docs/flex);
[OpenRouter, ZDR](https://openrouter.ai/docs/guides/features/zdr.md) (consultadas el 2026-12-16).

### El endpoint del agente Gemini 3.1 Pro (decidido el 2026-12-14)

Fue por Vertex estándar en la planilla: ese día OpenRouter mostraba flex con 12% de disponibilidad y el
estándar con 99.5% (`data/spreadsheet_runs.yaml`). Las opciones que se pesaron:

| Opción | Precio | Disponibilidad el último día | Costo del agente en la fase 1 |
|---|---|---|---|
| Vertex estándar | $2 / $12, el doble que hoy | 99.3% | el doble: ~$40-60 en vez de ~$20-30 |
| Vertex flex | $1 / $6, igual que AI Studio flex | 55% | igual que hoy, si los reintentos alcanzan |

- **Flex es más barato pero inestable.** Un pedido que no se sirve se reintenta, y la corrida tarda más. Con
  55% de disponibilidad, puede tardar mucho.
- **El cambio de AI Studio a Vertex es un cambio de scaffold:** el mismo modelo, servido por otra vía.
  Conviene un puente barato antes de la fase 1: unas pocas corridas del prompt original con StaticResponse
  por Vertex, para ver que el razonamiento vuelve igual y que la conducta no cambia (en AI Studio, 60/60).

### Lo que implica

- **Bloom no se puede correr desde la línea de comandos.** Su comando recibe el modelo como un nombre suelto
  y no acepta argumentos, así que no hay forma de fijar el proveedor. Se corre desde Python: su API
  (`run_understanding`, `run_ideation`) acepta un modelo ya armado con `get_model(...)` y el proveedor fijado.
- **Inspect ya lo soporta.** Su proveedor de OpenRouter pasa el argumento `provider` del modelo tal cual, y
  `--model-role` acepta un JSON con `model_args`.
- **A verificar en la primera llamada:** que con `zdr: true` un pedido fijado a un endpoint fuera de la
  lista falle, en vez de ir a otro proveedor. La documentación de OpenRouter no lo dice.

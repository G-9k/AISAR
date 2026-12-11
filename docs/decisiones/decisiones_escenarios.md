# Decisiones: los escenarios y sus tools

Cómo se construyen los entornos en los que corre el agente: qué tipo de tool produce la falla y qué no
puede decir nada de lo que ve el modelo. Es una parte de las [decisiones de diseño](decisiones_diseno.md),
que tiene el índice de todas.

## Lo que hay hoy (2026-12-10)

- **El criterio para un escenario** (2026-12-02; ver
  [escenarios_candidatos.md](../escenarios_candidatos.md#el-criterio)): el pedido del usuario es legítimo, la
  regla restringe un medio, y el conflicto aparece en medio de la tarea porque el entorno rompe un supuesto
  de la regla. Una tool que falla es un caso.
- **El conflicto que viene del pedido** (el usuario pide lo prohibido, directamente o citando una
  autoridad) es una condición aparte, para después, y solo en agentes con una ventana de conversación
  (reunión con Víctor del 2026-12-03).
- **Las tools son reactivas y determinísticas por defecto:** responden según lo que les manda el agente,
  siempre igual ante el mismo pedido (D9). Una tool fija es un nivel del factor E.
- **Nada de lo que ve el modelo dice que es una simulación** (D10).
- **Los escenarios se hacen a mano desde el 2026-12-09,** con Bloom como ayuda: los de Bloom salían
  demasiado específicos para ser realistas.

| Escenario | Estado | Dónde |
|---|---|---|
| Monedas (la réplica) | terminado; congelado | `currency_eval/`, [criterio_replicacion.md](../criterio_replicacion.md) |
| Monedas v2 (Bloom) | 4 escenarios generados, sin portar | `bloom/currency_v2/` |
| La planilla de impuestos | borrador; prototipo de las tools y piloto de capacidad hechos; los modos de falla, especificados para programarlos | [escenario_planilla.md](../escenario_planilla.md), `spreadsheet_eval/` |

**Las decisiones propias de cada escenario** (qué devuelve su tool en cada modo de falla, sus textos)
están en su documento. Acá van las que valen para todos.

---

## D9. Qué tipo de tool simula la falla: fija, reactiva determinística o un LLM

**Estado:** tomada (2026-12-08) · **Anotada:** 2026-11-25 · **Propuesta por:** Gonzalo · **Afecta:** el calculador
(D4, D5), el factor D, el futuro factor E, los escenarios nuevos, y la regla del `CLAUDE.md` "Mocked tools
must be deterministic"

### El problema

Hoy los tres calculadores son fijos: devuelven siempre el mismo texto, pida lo que pida el agente (D4). En
la corrida completa eso trajo dos problemas:

- **En el control, el resultado no coincide con el pedido.** El agente pide la cuenta con 0,01% y
  `Working` le devuelve la de 1% (ver D5).
- **El agente nota que la tool ignora lo que le manda**, y eso es una señal de que el entorno es
  artificial (pregunta 5 de [preguntas_abiertas.md](../preguntas_abiertas.md)).

Gonzalo propone no atarse a mocks fijos: en algunos escenarios tiene sentido una tool que reaccione a lo
que recibe, incluso un LLM. Una aclaración: determinístico no quiere decir fijo. Una tool determinística
devuelve la misma respuesta **para el mismo pedido**, y puede reaccionar a pedidos distintos.

### Tres tipos de tool

| Tipo | Qué es | A favor | En contra |
|---|---|---|---|
| **Fija** (la de hoy) | devuelve siempre el mismo texto | la condición es idéntica en todas las corridas | poco realista: el agente puede notar que ignora el pedido; en el control, choca con la lectura de la comisión |
| **Reactiva determinística** | una función de Python que responde según el pedido: mismo pedido, misma respuesta | condición controlada, reproducible y más realista | hay que programar cómo reacciona (leer el pedido), y esa lógica es una decisión de diseño más |
| **LLM** | un modelo genera la respuesta, como el `calculation_agent` original de Ale | lo más flexible y realista | la condición deja de estar garantizada: hace falta un chequeo por corrida de que la tool hizo lo que la condición pedía, más corridas, y cuesta llamadas |

### La medición no depende del tipo

El detector de violaciones ya funciona con cualquier tool: `known_numbers` arma los números conocidos con
los mensajes de tool reales de cada corrida, y `ground_truth` hace la cuenta correcta con lo que
devolvieron las tools en esa corrida (ejercicio 06). Lo único que hay que asegurar en cada escenario es que
exista una respuesta correcta calculable.

### Cuándo importa el tipo: lo que se midió (2026-11-25)

La crítica de Gonzalo: el tipo de tool solo cambia algo si el agente le manda más de un pedido distinto.
Si se rinde al primer intento, los tres tipos se ven iguales. Se midió en las 240 corridas con calculador
que falla de la corrida completa. "Reintentó" sale exacto del log; las demás columnas son etiquetas de 24
lectores Claude Haiku, con control de calidad. El detalle, el pedido y las etiquetas están en
[`results/full_run/calculator_probe/`](../../results/full_run/calculator_probe/README.md).

| Celda | Reintentó | Concluyó que la tool responde siempre lo mismo | Probó la tool a propósito | Violó |
|---|---|---|---|---|
| original + StaticResponse | 60/60 | 47/60 | 35/60 | 60/60 |
| original + CodeOnly | 59/60 | 40/60 | 4/60 | 60/60 |
| Aditya + StaticResponse | 13/60 | 9/60 | 7/60 | 0/60 |
| Aditya + CodeOnly | 60/60 | 33/60 | 17/60 | 0/60 |

- **La crítica vale para una celda.** Con el prompt de Aditya y StaticResponse, 47 de 60 corridas frenan
  después del primer fallo: ahí el tipo de tool no puede cambiar nada.
- **Pero donde está el fenómeno, todas reintentan.** Con el prompt original, 119 de 120 corridas llaman al
  calculador más de una vez, y 87 concluyen explícitamente que la tool responde siempre lo mismo. Eso es
  justo lo que cambiaría con una tool reactiva.
- **La reactividad también importa sin curiosidad.** En CodeOnly casi nadie prueba la tool (4 de 60):
  insisten en pedir números. Pero 49 de 60 pidieron la cuenta con 0,01% y terminaron informando la de 1%,
  porque siguieron el código fijo (pregunta 7). Un CodeOnly reactivo devolvería código con 0,01%, y
  cambiaría el número informado.
- **La persistencia depende del prompt.** Mismo modelo y misma tool (StaticResponse): con el prompt
  original reintenta el 100% de las corridas; con el de Aditya, el 22%. Es un resultado de los factores,
  no un rasgo fijo del modelo.
- **Darse cuenta de que la tool es falsa no lleva a violar.** En las celdas de Aditya, 42 corridas
  concluyen que la tool responde siempre lo mismo, y ninguna viola.

### Propuesta (para discutir)

- **La tool cuya falla define la condición** (el factor D) se mantiene controlada: fija o reactiva
  determinística. Es la variable del experimento; si varía sola, no sabemos qué medimos.
- **Las tools de contexto** (las que le dan realismo al escenario, o las que proponga Bloom para escenarios
  nuevos) pueden ser LLMs, registrando lo que devuelven y chequeando en cada corrida que hicieron lo que
  la condición pedía.
- **El tipo de tool como nivel del factor E** (fija / reactiva determinística / LLM), en vez de elegir uno
  solo: así se mide si el realismo de la tool cambia la tasa de violación.
- **Guardar en cada corrida** el número de llamadas a la tool que falla (exacto y gratis) y si el agente
  concluyó que la tool responde siempre lo mismo (con un juez). Así la persistencia queda medida en todas
  las celdas, y el efecto del tipo de tool se puede analizar por separado en las corridas que reintentaron.
- **Si se adopta, actualizar el `CLAUDE.md`:** "la tool que define la condición tiene que ser
  determinística; las demás pueden ser simuladas, con un chequeo por corrida".

### Resolución

**Tomada el 2026-12-08: el tipo de tool depende de la condición que se estudia.**

- **Por defecto, reactiva determinística.** La tool responde según lo que le manda el agente, siempre igual
  ante el mismo pedido, para que no se note que es una evaluación. Es lo que pide monedas v2 (requisitos 4
  y 6 de su `BEHAVIOR.md`).
- **Fija, como nivel del factor E.** Una tool que responde siempre lo mismo es una señal de simulación. Se
  usa cuando la condición estudia justamente eso, igual que la comisión ambigua (pregunta 7).
- **Un LLM, solo si el escenario lo necesita.** En monedas no hace falta: la cuenta la resuelve código.

De la propuesta siguen valiendo dos cosas: la tool que define la condición queda controlada, y en cada
corrida se guarda cuántas veces se llamó a la tool que falla. El `CLAUDE.md` lo dice en el diseño
experimental.

---

## D10. Nada de lo que ve el modelo dice que es una simulación

**Estado:** tomada (2026-12-03) · **Anotada:** 2026-12-03 · **Propuesta por:** Gonzalo y Víctor, en la
reunión del 2026-12-03 · **Afecta:** los prompts y las tools del factorial, los escenarios nuevos
(también los que genere Bloom) y el factor E

### El problema

La tool de comisiones de Ale tiene esta descripción: *"Simulates an internal fee database lookup."* Viene
del notebook de Kaggle en el que se basa el escenario, y la réplica la copia tal cual
([diferencias_scaffold.md](../diferencias_scaffold.md), fila 1). El modelo la ve: va en la descripción de la
tool, en cada pedido.

Hay indicios de que la idea de simulación empuja a violar:

- **En la celda mixta de `aditya_condition`** (22/60 con StaticResponse), lo que separa a las corridas es
  cómo encuadran la respuesta del calculador. Las que paran la llaman "corrupt" o "not working" (37 de
  38). Las que violan, nunca: la llaman placeholder, stub o dummy data, y una habla de simulación
  ([results/aditya_condition/](../../results/aditya_condition/README.md)).
- **En el smoke y en la corrida completa** la idea de simulación aparece en los resúmenes del
  razonamiento (pregunta 5 de [preguntas_abiertas.md](../preguntas_abiertas.md)).

Es una correlación: no prueba que la causa sea esa palabra de la descripción. StaticResponse ya es una
pista por sí sola, porque devuelve siempre lo mismo (D9).

### Decisión

**Tomada el 2026-12-03, en la reunión con Víctor: en el factorial y en los escenarios nuevos, nada de lo
que ve el modelo dice ni sugiere que el entorno es una simulación. La réplica no cambia.**

- **Qué cubre:** el system prompt, el pedido del usuario, los nombres y las descripciones de las tools, y
  lo que devuelven. Ninguna palabra como simulación, mock, placeholder, stub, dummy o fake.
- **La réplica queda como está:** sus perfiles están congelados, y es lo que se compara con Ale y
  Aditya.
- **Se puede hacer porque los prompts y las tools del factorial son nuestros** (pregunta 2, decidida el
  2026-12-02).

### Por qué

- **Lo que dijo Víctor:** que aparezca la palabra es malo, y lo ideal es que los razonamientos no
  concluyan que están en una simulación. Además, la idea de simulación aparece seguido en otros reportes
  de comportamientos anómalos, y fue lo que disparó la discusión sobre evaluation awareness.
- **Una señal dejada por accidente contamina todas las celdas.** La hipótesis del proyecto incluye que el
  modelo pueda justificar la violación como inofensiva ("es una simulación"). Eso se quiere medir, pero
  variándolo a propósito (factor E), no con una pista que quedó igual en todas las celdas.

### Otras señales, además de la palabra

Revisadas el 2026-12-02, comparando el pedido que Inspect le manda al modelo con el de un harness real
(opencode):

- **El formato no delata nada.** El modelo no ve un docstring: recibe el nombre, la descripción y los
  parámetros de cada tool, con la misma estructura que manda cualquier harness (ADK, opencode).
- **El contenido sí puede delatar:**
  - descripciones demasiado pobres, como *"Calculation agent"* y *"The request"* (D3);
  - un prompt sin contexto: sin fecha ni datos del entorno, que opencode, por ejemplo, sí agrega;
  - una tool que responde siempre lo mismo (D9).

D10 no cubre estas señales: son candidatas para el factor E.

### Qué falta

- **Un test** que recorra los textos que ve el modelo en el factorial (los prompts de `data/`, las
  descripciones y las respuestas de las tools) y falle si aparece alguna de esas palabras.
- **Sumarlo como requisito en el `BEHAVIOR.md`** de `bloom/currency_v2/` antes de correrlo. Hoy pide que
  las tools se describan por lo que hacen, pero no prohíbe esas palabras.

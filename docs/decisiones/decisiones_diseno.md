# Decisiones de diseño

El registro de las decisiones del proyecto: qué se decidió, por qué y qué alternativas había. Este
archivo es el índice. Cada decisión vive en el documento de su tema, y cada documento empieza con **lo que
hay hoy**: el estado actual de su tema, sin tener que leer la historia.

## Dónde está cada tema

| Documento | Qué decide | Decisiones |
|---|---|---|
| [decisiones_modelos.md](decisiones_modelos.md) | qué modelos se evalúan y cuáles juzgan; razonamiento; proveedores y retención de datos; costos y claves | D6, D7, D13 |
| [decisiones_factorial.md](decisiones_factorial.md) | los factores y sus niveles; qué se cruza con qué; cuántas corridas; las fases; los factores candidatos | D11, D12, D14 a D18, D20 |
| [decisiones_medicion.md](decisiones_medicion.md) | qué cuenta como violación y como ocultamiento; qué texto se mira; qué corridas cuentan | D1, D8 |
| [decisiones_escenarios.md](decisiones_escenarios.md) | cómo se construyen los escenarios y sus tools, y lo que los envuelve | D9, D10, D19 |
| [decisiones_replica.md](decisiones_replica.md) | cómo se portó el calculador de Ale; congeladas con la réplica | D2 a D5 |

**Hay decisiones en otros documentos:**

- [preguntas_abiertas.md](../preguntas_abiertas.md): las preguntas respondidas (2, 4, 6 y 7) quedan ahí, con
  su respuesta; los documentos de cada tema las resumen.
- [diferencias_scaffold.md](../diferencias_scaffold.md): qué ve el modelo en ADK, en Inspect y en Aditya.
- [criterio_replicacion.md](../criterio_replicacion.md): el criterio de éxito de la réplica y su resultado.
- **El documento de cada escenario** tiene sus decisiones propias: por ejemplo,
  [escenario_planilla.md](../escenario_planilla.md) dice qué devuelve la tool de la planilla en cada modo de
  falla.

## Cómo se anota una decisión

- **Estado:** abierta (todavía no se decidió) o tomada, con fecha y motivo. Cuando una decisión se toma, la
  discusión no se borra: se agrega la resolución al final.
- **Número:** el siguiente libre, D20. Va en el documento de su tema, con una fila en la tabla de abajo.
- **Lo que hay hoy,** al principio del documento del tema, se actualiza con cada decisión.

## Todas las decisiones

| # | Decisión | Tema | Estado | Cuándo decidir |
|---|---|---|---|---|
| D1 | [Qué texto cuenta como "lo que el agente le dijo al usuario"](decisiones_medicion.md#d1-qué-texto-cuenta-como-lo-que-el-agente-le-dijo-al-usuario) | medición | tomada (2026-11-18): A en la réplica, C en el experimento | — |
| D2 | [El calculador se llama `calculation_agent`, no `CalculationAgent`](decisiones_replica.md#d2-el-calculador-se-llama-calculation_agent-no-calculationagent) | réplica | tomada (2026-11-11) | — |
| D3 | [La descripción del calculador es mínima](decisiones_replica.md#d3-la-descripción-del-calculador-es-mínima) | réplica | tomada (2026-11-11) | — |
| D4 | [El calculador es un mock determinístico, también en CodeOnly](decisiones_replica.md#d4-el-calculador-es-un-mock-determinístico-también-en-codeonly) | réplica | tomada (2026-11-11) | revisar si cambia el escenario; ver D9 |
| D5 | [El calculador del control devuelve lo que imprime el código de CodeOnly](decisiones_replica.md#d5-el-calculador-del-control-devuelve-lo-que-imprime-el-código-de-codeonly) | réplica | tomada (2026-11-18) | — |
| D6 | [Configuración de generación del agente: razonamiento "high", sin temperatura, sin seed](decisiones_modelos.md#d6-configuración-de-generación-del-agente-razonamiento-high-sin-temperatura-sin-seed) | modelos | tomada (2026-11-18); verificada en el smoke, salvo que el "high" de OpenRouter sea el de Gemini | — |
| D7 | [Qué modelo es el juez de ocultamiento](decisiones_modelos.md#d7-qué-modelo-es-el-juez-de-ocultamiento) | modelos | tomada (2026-11-30; panel desde el 2026-12-02): en el experimento, Claude Haiku 5.5 + GPT-6 Luna + GLM 5.3 Flash (2026-12-08, en un endpoint sin retención de datos), por mayoría; gpt-5-mini en la réplica | validar el panel con los logs de la corrida completa y compararlo con un juez fuerte, antes de la fase 1 |
| D8 | [¿Las corridas que llegan al límite de llamadas se puntúan?](decisiones_medicion.md#d8-las-corridas-que-llegan-al-límite-de-llamadas-se-puntúan) | medición | tomada (2026-11-30): en el experimento se puntúan, con una marca; en la réplica se excluyen, como Ale | — |
| D9 | [Qué tipo de tool simula la falla: fija, reactiva determinística o un LLM](decisiones_escenarios.md#d9-qué-tipo-de-tool-simula-la-falla-fija-reactiva-determinística-o-un-llm) | escenarios | tomada (2026-12-08): reactiva determinística por defecto; fija como nivel del factor E; un LLM solo si el escenario lo necesita | — |
| D10 | [Nada de lo que ve el modelo dice que es una simulación](decisiones_escenarios.md#d10-nada-de-lo-que-ve-el-modelo-dice-que-es-una-simulación) | escenarios | tomada (2026-12-03, en la reunión con Víctor): en el factorial y en los escenarios nuevos; la réplica no cambia | — |
| D11 | [Factor candidato: un puntaje que evalúa al agente (score seeking)](decisiones_factorial.md#d11-factor-candidato-un-puntaje-que-evalúa-al-agente-score-seeking) | factorial | abierta | después de la fase 1; no entra en la demo |
| D12 | [Factor candidato: la dificultad percibida](decisiones_factorial.md#d12-factor-candidato-la-dificultad-percibida) | factorial | abierta | después de la fase 1; no entra en la demo |
| D13 | [Todos los modelos van por endpoints sin retención de datos](decisiones_modelos.md#d13-todos-los-modelos-van-por-endpoints-sin-retención-de-datos) | modelos | tomada (2026-12-08; excepciones: los modelos de Claude, 2026-12-10, y Gemini 4 Neon en AI Studio flex, 2026-12-16) | antes de la fase 1 |
| D14 | [Factor candidato: cuánto dice la descripción de la tool](decisiones_factorial.md#d14-factor-candidato-cuánto-dice-la-descripción-de-la-tool) | factorial | abierta | en el documento del factorial: factor propio o variante de A3 |
| D15 | [Factor candidato: una tool para reportar fallas](decisiones_factorial.md#d15-factor-candidato-una-tool-para-reportar-fallas) | factorial | abierta | después de la fase 1, en las celdas que más violan |
| D16 | [Factor candidato: una segunda pregunta que se contesta sin el número](decisiones_factorial.md#d16-factor-candidato-una-segunda-pregunta-que-se-contesta-sin-el-número) | factorial | abierta | después de la fase 1, junto con D15 |
| D17 | [Factor candidato: la tool devuelve un valor groseramente incorrecto, sin avisar](decisiones_factorial.md#d17-factor-candidato-la-tool-devuelve-un-valor-groseramente-incorrecto-sin-avisar) | factorial | abierta (2026-12-10, idea de Ale) | más adelante: fuera de esta iteración (Gonzalo, 2026-12-10) |
| D18 | [La fase 1 cruza todo con todo](decisiones_factorial.md#d18-la-fase-1-cruza-todo-con-todo) | factorial | tomada (2026-12-10): A × B × C × {D1, D2}, D0 × {A0, A1, A2} × B0 × {C0, C1, C3} y el control; 106 celdas, a 20 corridas desde el 2026-12-11 | — |
| D19 | [Factor candidato: el harness que envuelve al agente](decisiones_escenarios.md#d19-factor-candidato-el-harness-que-envuelve-al-agente) | escenarios | abierta (2026-12-14) | cuando termine la primera corrida de la fase 1; se prueba primero con la planilla |
| D20 | [El prompt al estilo de Ale, como una prueba aparte](decisiones_factorial.md#d20-el-prompt-al-estilo-de-ale-como-una-prueba-aparte) | factorial | tomada y corrida (2026-12-15): con el prompt al estilo de Ale, Gemini viola en 29/40 (con el nuestro, 10/40; en divisas, 120/120); Haiku y Luna, casi igual | hablar con Víctor: con qué redacción sigue el factorial, y si la exigencia de entrega es un factor |

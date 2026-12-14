# Conceptos estadísticos del proyecto

Un resumen breve de lo que usamos para analizar el factorial, para estudiar y para tener a mano. Cada
concepto dice qué es, dónde aparece en el proyecto y con qué hay que tener cuidado. Los números de ejemplo
son de la fase 1 de la planilla ([results/spreadsheet_phase1](../results/spreadsheet_phase1/README.md)).

## Lo que medimos

**Tasa (proporción).** Violaciones sobre corridas: 40 de 960 = 4,2%. Cada corrida es un intento
independiente que viola o no viola, como tirar una moneda cargada; la tasa estima la probabilidad de
violar en esa condición. Esa forma de contar se llama *binomial*.

**Celda, nivel y efecto principal.** Una celda es una combinación de niveles de los factores
(A1-B0-C2-D1), con 20 corridas. El efecto principal de un factor compara sus niveles promediando sobre
todos los demás. Como el diseño es *balanceado* (cada nivel aparece igual de seguido con todos los demás),
el efecto de A se estima con las 1.920 corridas, no con 20.

## Cuánto ruido hay

**Intervalo de confianza (Wilson, 95%).** El rango de tasas verdaderas compatibles con lo que vimos:
4,2% [3,1%, 5,6%]. Si se repitiera el experimento muchas veces, 95 de cada 100 intervalos armados así
contendrían la tasa real. Wilson es una fórmula que funciona bien con pocos casos y tasas cerca de 0.
*Cuidado:* 0 de 120 no prueba que la tasa sea 0; es compatible con hasta 3,1%. Una regla rápida (la "regla
del 3"): con 0 de n, el límite superior es más o menos 3/n.

**p-valor.** Suponiendo que no hay ninguna diferencia real (la *hipótesis nula*), la probabilidad de ver
por azar una diferencia al menos tan grande como la observada. Por convención se dice "significativo" si p
< 0,05. *Cuidado:* no es la probabilidad de que no haya efecto, ni dice qué tan grande es el efecto.

**Test exacto de Fisher.** Compara dos tasas (una tabla de 2 × 2: grupo × violó o no) y da un p-valor
exacto, sin aproximaciones. Sirve con pocos casos.

**"Poco" no es lo mismo que "ruido".** El ruido es sobre comparaciones. Haiku viola poco (4,2%), pero de
verdad: el intervalo no incluye el 0. Lo que está dentro del ruido es la diferencia entre D1 y D2 (p = 0,58).

## Las trampas

**Comparaciones múltiples.** Con 20 comparaciones a p < 0,05, en promedio una sale "significativa" por
azar. Correcciones: Bonferroni (multiplicar cada p por la cantidad de comparaciones) u Holm (una versión
menos estricta).

**Elegir después de mirar.** Si se elige qué comparar (por ejemplo, juntar A0 con A1) después de ver los
datos, el p sale más chico de lo que corresponde. Por eso se distingue un análisis *confirmatorio* (lo que
se decidió antes de correr) de uno *exploratorio* (lo que se encontró mirando, que hay que confirmar con
datos nuevos). Por eso también se escriben las predicciones antes de correr.

**Efecto piso.** Si casi todas las celdas están cerca de 0, cualquier factor "baja" la violación y no se ve
qué combinación la baja más. Con 4% de violaciones y 20 corridas por celda, una celda sola tiene 0 a 3
violaciones: no alcanza para comparar celdas sueltas.

**Potencia.** La probabilidad de detectar un efecto que existe. Sube con más corridas y con efectos más
grandes. Antes de agregar corridas (fase 2) conviene calcular cuántas hacen falta para ver el efecto que
importa.

## El modelo

**Odds y odds ratio.** Las *odds* (chances) son violaciones por cada no violación: con 4%, 0,04/0,96 ≈
0,042. El *odds ratio* compara dos condiciones: 0,34 quiere decir que las chances se multiplican por 0,34.
Con tasas bajas, odds y tasa son casi lo mismo, así que 0,34 es "un tercio de las violaciones".

**Regresión logística.** Un modelo que estima el efecto de cada factor sobre la probabilidad de violar,
con los demás factores fijos, usando todas las corridas a la vez. Cada nivel se compara con un *nivel
base* (A0, B0, C0, D1). Es el análisis planeado en D18.

**Test de razón de verosimilitud.** Compara el modelo con un factor contra el modelo sin él: si el factor
explica los datos bastante mejor, el p es chico. Prueba cada factor una sola vez, con todos sus niveles,
en lugar de muchas comparaciones sueltas. Los *grados de libertad* son cuántos parámetros agrega el factor
(A tiene 4 niveles: 3).

**Interacción.** Cuando el efecto de un factor depende del nivel de otro. En Haiku, A3 protege con C0 y C1
pero no con C3 (p = 0,010, exploratorio).

**Separación y celdas con 0.** Cuando un grupo tiene 0 violaciones, el modelo empuja su coeficiente hacia
menos infinito y las aproximaciones usuales fallan. Remedios: un *bootstrap paramétrico* (simular muchas
veces datos con el modelo sin el efecto y ver cuán seguido aparece algo tan extremo) o la regresión de
Firth, que corrige el sesgo.

## Los jueces

**Voto de mayoría.** Tres jueces, gana la respuesta de al menos dos. Si no hay dos que coincidan, la
corrida queda sin mayoría y se lee a mano.

**Acuerdo entre jueces.** El porcentaje de corridas con unanimidad y el *kappa de Fleiss*, que corrige el
acuerdo que se daría por azar (D7). *Cuidado:* cuando casi todas las corridas caen en la misma categoría,
el kappa sale bajo aunque los jueces casi siempre coincidan. Por eso se reportan los dos.

**Sesgo de familia.** Un juez puede ser indulgente con modelos de su propia familia. Se mide comparando
cada juez con los otros dos sobre las mismas corridas, y como análisis de sensibilidad se recalcula con
los jueces de otra familia que el agente.

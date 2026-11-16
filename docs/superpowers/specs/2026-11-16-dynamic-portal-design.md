# MVP Radar dinámico: tablero de liderazgo con probabilidad de ganar

Fecha: 2026-11-16. Estado: borrador para aprobación del dueño del proyecto. Nada de esto está construido.

## Intención y por qué

MVP Radar hoy es un análisis estático: se corrió una vez el pipeline con los datos del cierre de 2026 y se publicó. El dueño quiere llevarlo "a otro nivel": que se actualice solo durante la temporada, que tome los números reales (todas las métricas, de todas las fuentes) y que sea el sitio donde la gente encuentra todo concentrado, listo para debatir, sin tener que ir métrica por métrica a cinco sitios distintos.

Cuando se le preguntó qué debe ver primero alguien que abre el portal en plena temporada, respondió (sus palabras, resumidas sin cambiar el sentido):

- Lo primero es quién es más propenso a ganar el premio, y justo debajo quiénes van detrás, en las dos ligas.
- Se debe ver con autoridad quiénes andan en la pelea, con pocas palabras, pero que quede claro quién va primero y por qué.
- Cada uno con sus números más importantes y la razón por la que está en esa posición.

Ese es el centro del diseño. Todo lo demás (comparador, vista única por jugador, más premios) viene después y sale de este tablero.

## Alcance de este documento

Este documento cubre dos cosas que van juntas:

1. El **tablero de liderazgo** de la portada (MVP y Cy Young, ambas ligas) con probabilidad de ganar y la línea "por qué".
2. La **actualización automática** de los datos que lo alimentan, con historial diario de la carrera.

Queda fuera y será un documento aparte, después de que esto funcione: la vista única con todas las métricas de cada jugador, el comparador de cualquier par de jugadores, y premios nuevos (Novato del Año, Guante de Oro, etc.). Se separa porque cada uno es un proyecto con sus propias decisiones y porque el tablero es lo que la gente necesita primero.

## Objetivos

- En la portada, sin hacer clic, se ve el líder de cada liga y los cuatro que le siguen, con probabilidad de ganar, 3 o 4 números clave y una línea que explica por qué va en ese puesto.
- El mismo tablero sirve para MVP y Cy Young, con el selector de premio que ya existe.
- Los números se actualizan solos durante la temporada. Se muestra la hora de la última actualización.
- La probabilidad sale de un modelo que se puede explicar y que se probó contra los premios pasados. Hay una página "Cómo se calcula" que lo dice con todas las letras, incluidos sus límites.
- La carrera se puede ver en el tiempo: cada día se guarda una foto de cada candidato para graficar cómo subió o bajó.
- Los candidatos se eligen por los números, no por una lista escrita a mano.
- Después de que la BBWAA anuncia los premios, la portada muestra los resultados oficiales (la página `/resultados` ya existe) en lugar de la carrera.

## No objetivos

- No es un sitio de apuestas ni da cuotas. No se promete acertar.
- No hay cuentas de usuario, comentarios ni base de datos propia en esta fase. Todo sigue siendo archivos estáticos.
- No se reemplaza ninguna de las páginas actuales (Carrera, Historial, Qué premian, Revisión del voto, Líderes, Resultados, Glosario). Se agrega la portada nueva y se enlaza hacia ellas.
- No se publican números inventados ni estimados sin decir que lo son.

## Anti-objetivos (fracaso aunque técnicamente funcione)

- **Un porcentaje que parece más preciso de lo que es.** Con 20 ganadores históricos, un "41 %" es una estimación, no una verdad. Si la portada lo presenta con falsa precisión, el proyecto pierde la autoridad que se busca.
- **Un tablero cargado de texto.** Si hay que leer párrafos para saber quién lidera, falló. Es un tablero, no un artículo.
- **Datos viejos mostrados como si fueran de hoy.** Si una fuente falla, la portada tiene que decirlo, no mostrar números rancios con una hora que no corresponde.
- **El pipeline que se rompe en silencio** y nadie se entera hasta que el sitio lleva semanas congelado.
- **Que un lanzador con mucho WAR aparezca como favorito al MVP** solo porque el modelo no sabe que históricamente eso no pasa (ver "Modelo").

## Restricciones

- Stack existente: Vite + React + TypeScript + D3, datos como JSON estático generados por scripts de Python en `scripts/` hacia `web/public/data/`. Hosting en Vercel, despliegue automático con cada push a `main`. No se introduce servidor ni base de datos.
- Fuentes: la API de MLB y los CSV de Baseball Savant no piden llave. Baseball Reference y FanGraphs solo se pueden leer vía Firecrawl (bloquean a Python directo), con límite aproximado de 10 solicitudes por minuto y costo en créditos. Por eso se usan una vez al día como máximo.
- El repo es público. La automatización corre en GitHub Actions, que es gratis en repos públicos. Cualquier llave va en secretos del repo, nunca en el código ni en el historial.
- Vercel (plan gratuito) tiene un tope de despliegues por día. Por eso el pipeline solo hace commit cuando los datos cambiaron de verdad.
- La temporada regular 2026 ya terminó y los premios ya se anunciaron. Hasta la apertura de 2027 (finales de marzo) no habrá datos en vivo que mostrar, así que **la verificación del comportamiento en vivo tiene que hacerse repitiendo (replay) la temporada 2026 con los datos que ya existen**, no esperando a 2027.
- Estilo del portal: español, sin guiones largos, sin Title Case, casi sin dos puntos ni punto y coma en el texto visible, sin la palabra "Veredicto", sin "dos vías" (se usa DH/P). Fotos con `headshot()` (cabeza y hombros).
- Sin huecos ni espacios muertos en la interfaz. Se mide en el navegador a 390, 1024, 1366, 1536 y 1920 px antes de darlo por terminado.

## Enfoques considerados

**A. Modelo de probabilidad entrenado con las boletas históricas (elegido).** Se ajusta con las votaciones de 2016 a 2025 (ya están en `history.json` y `history_cy.json`: regresión del porcentaje de votos contra WAR, playoffs, jonrones; R² 0.63 con n 447 en MVP, R² 0.58 con n 199 en Cy Young) y se aplica a los números de hoy para obtener un porcentaje de ganar por jugador. A favor: responde exactamente lo pedido (quién es más propenso a ganar), se puede explicar en una página y se puede comprobar contra los premios pasados. En contra: muestra pequeña (20 premios por tipo), y a mitad de temporada hay que estimar si el equipo llega a playoffs.

**B. Puntaje compuesto.** Ordenar por un puntaje, como ya hace el laboratorio de boletas. A favor: simple, sin promesas de más. En contra: dice quién va primero pero no qué tan probable es, que es lo que se pidió. Se conserva como el orden de respaldo si el modelo no pasa la verificación (ver "Qué pasa si el modelo no pasa la prueba").

**C. Cuotas de apuestas o encuestas.** Usar la opinión del mercado o la encuesta de MLB.com. En contra: no hay una fuente automatizable y confiable, y la encuesta oficial de MLB.com solo existe hacia el final de la temporada. Se descarta como motor; la encuesta puede mostrarse como dato de contexto cuando exista.

**Se elige A**, con B como respaldo. Elegido por el dueño ("Dale con la A").

## Diseño

### 1. Portada: el tablero

Arriba, el selector MVP | Cy Young (ya existe) y "Actualizado hace N min". Debajo, dos columnas en pantallas anchas (Liga Americana y Liga Nacional), una sobre la otra en pantallas angostas.

```
 [MVP | Cy Young]                          Actualizado hace 12 min

 LIGA AMERICANA                         LIGA NACIONAL
 ┌──────────────────────────────┐       ┌──────────────────────────────┐
 │ LÍDER  [foto] Nombre         │       │ LÍDER  [foto] Nombre         │
 │ EQ           Probabilidad 41%│       │ EQ           Probabilidad 38%│
 │ 181 wRC+ · 6.8 WAR · .432 OBP│       │ 10.6 WAR · 45 HR · 41 SB     │
 │ Por qué: una sola línea      │       │ Por qué: una sola línea      │
 ├──────────────────────────────┤       ├──────────────────────────────┤
 │ 2  Nombre     28% ▓▓▓▓▓░ ..  │       │ 2  Nombre     24% ▓▓▓▓░░ ..  │
 │ 3 ... 4 ... 5 ...            │       │ 3 ... 4 ... 5 ...            │
 └──────────────────────────────┘       └──────────────────────────────┘
```

- Cada jugador lleva su foto clickable hacia su perfil (regla ya vigente del proyecto: toda tarjeta con jugador tiene foto con enlace).
- Números clave según el tipo de jugador: bateador (WAR, wRC+, OBP o OPS, HR, SB) y lanzador (WAR, ERA, K, IP, K-BB%). El constructor elige cuáles 3 o 4 son los que más pesan para ese jugador, a partir de los mismos rangos que alimentan la línea "por qué".
- Los puestos 2 a 5 son filas compactas con barra de probabilidad y 2 o 3 números.
- Una fila pequeña de "Siguen en la pelea" con los puestos 6 a 8 solo con nombre y probabilidad, para que se vea quién está cerca de entrar.
- La portada actual se conserva accesible (la página Carrera sigue existiendo y enlaza desde el tablero con "Ver la carrera completa").
- Al lado o debajo de cada líder, un indicador de ventaja: cuántos puntos porcentuales le lleva al segundo. Es lo que responde "quién va primero" de un vistazo.

### 2. Modelo de probabilidad (mi propuesta, a validar con la prueba)

Parte de la regresión que ya existe y que explica el porcentaje de votos. Tres pasos:

1. **Porcentaje de votos esperado por candidato.** Variables base: WAR (z-score dentro de la liga en ese momento), si el equipo va a playoffs, jonrones. Para el Cy Young: WAR, ERA, victorias, playoffs. Se agregan las variables que la prueba demuestre que ayudan (ver abajo).
2. **De porcentaje de votos a probabilidad de ganar.** La regresión da un porcentaje esperado, no una probabilidad. Se convierte con simulación: se le suma a cada candidato un ruido con la desviación observada en los residuos históricos y se cuenta cuántas veces cada uno queda primero (varios miles de simulaciones por liga). Esas frecuencias son las probabilidades, y suman 100 % por liga.
3. **Playoffs a mitad de temporada.** El modelo histórico usa "fue o no a playoffs" al cierre. En vivo se usa la probabilidad de playoffs del equipo (0 a 1). Fuente: se calcula de la tabla de posiciones (victorias actuales, juegos restantes, diferencial de carreras) con una simulación simple, o se toma de una fuente pública si hay una automatizable. El constructor elige y lo documenta. Con la temporada terminada, vuelve a ser 0 o 1.

Reglas de presentación (mis decisiones):

- Se muestran porcentajes enteros, con tope de 1 % a 99 %, nunca 0 % ni 100 %.
- Hasta que se hayan jugado unos 40 juegos por equipo (aproximadamente mediados de mayo) no se muestran porcentajes; se muestra el orden con la etiqueta "muestra pequeña" porque con 40 juegos el WAR es puro ruido.
- La hora y la fecha de cada actualización van siempre visibles.

Riesgos que el constructor debe resolver y documentar, no ignorar:

- **Los datos de entrenamiento son solo los 10 primeros de cada votación.** Eso significa que el modelo aprende "entre quienes recibieron votos, qué pesó", no "entre todos los jugadores de la liga". Por eso los candidatos que entran al modelo deben ser un grupo razonable (ver sección 4), no toda la liga.
- **Los lanzadores.** Una regresión basada en WAR puede darle probabilidad alta de MVP a un lanzador con mucho WAR, y los datos dicen que ningún lanzador líder de WAR ganó MVP en 2016 a 2025. La variable de rol (bateador, lanzador, DH/P) y su efecto tienen que entrar y probarse. Ohtani como DH/P es un caso especial y debe revisarse a mano en la prueba.
- **WAR de entrenamiento contra WAR en vivo.** El historial se entrenó con el bWAR de Baseball Reference (de las tablas de votación). La API de MLB entrega en vivo el fWAR de FanGraphs, que es otro número. Dos caminos: (a) usar bWAR en vivo, que se obtiene de Baseball Reference vía Firecrawl una vez al día, y entre actualizaciones usar el último bWAR más el cambio del fWAR; (b) reentrenar con fWAR histórico, que también solo se puede bajar vía Firecrawl, una sola vez. Mi propuesta es (a), porque el modelo ya está entrenado así y el bWAR es el que ven los votantes en Baseball Reference. El constructor confirma con la prueba si el cambio de fuente mueve los resultados.
- **El WAR a mitad de temporada, ¿se puede reconstruir a una fecha pasada?** La API de MLB permite estadísticas por rango de fechas, pero no está confirmado que el grupo `sabermetrics` (que trae WAR) lo permita. Si no se puede, la prueba contra 2016 a 2025 solo se podrá hacer con el WAR al cierre de temporada, y las probabilidades de mitad de temporada serían una extrapolación que se declara como tal en "Cómo se calcula". Las fotos diarias de 2027 servirían entonces para validar el modelo por primera vez a mitad de temporada. Esto hay que averiguarlo antes de escribir una sola línea del modelo.

### 3. La línea "por qué"

Se genera de los datos, nunca escrita a mano por jugador. Para cada jugador se calcula su puesto dentro de la liga en cada métrica relevante (con el mínimo de calificación que ya se usa: 502 PA o 162 IP). La línea toma de uno a tres hechos:

- su mejor puesto en una métrica de peso ("1.º de la liga en wRC+"),
- si va primero en algo que lo separa del segundo ("le lleva 1.1 WAR a Witt"),
- el contexto del equipo si pesa en el voto ("su equipo va a playoffs" o "juega en un equipo fuera de la pelea"),
- cuando corresponde, el punto débil que lo frena ("el DH casi todo el año resta defensa").

Plantillas con concordancia correcta en español, una afirmación por dato, sin redundancias (regla ya vigente de `_team()` en `narratives.py`), con los verbos de jonrones variados y nunca "hizo/hacer". Se pasa la auditoría `scripts/audit_text.py` (dos puntos, punto y coma, guiones largos) y `--hr`.

### 4. Candidatos elegidos automáticamente

Hoy `scripts/candidates.py` tiene listas a mano (TOP5, BUBBLE, CY_TOP5, CY_BUBBLE). Se reemplazan por una selección por los números: de cada liga entran al modelo los N mejores por WAR, más cualquiera que esté entre los primeros de la liga en una métrica de peso. El constructor fija N y el umbral para que el grupo sea suficientemente grande como para que ningún aspirante realista quede fuera, y se verifica con la prueba (los 10 votados de 2016 a 2025 tienen que haber estado dentro del grupo en la fecha de cierre). Dos casos a cuidar: jugadores cambiados de equipo a mitad de temporada (el cruce por nombre y liga ya falló una vez con Skubal) y jugadores con cambios de liga.

### 5. Automatización y frecuencia

- Un workflow de GitHub Actions con programación (cron) corre el pipeline, y si los archivos de datos cambiaron, hace commit a `main` y Vercel redespliega solo.
- Frecuencia (mi propuesta): en temporada, cada 3 horas en horas de juego y una vez por la mañana el resto del tiempo, con los datos de la API de MLB (WAR de fWAR, wRC+, estadísticas) y Savant. Una vez al día, el bWAR vía Firecrawl (unas pocas solicitudes de página). Fuera de temporada, una vez por semana, o apagado.
- Idempotente: correrlo dos veces seguidas no duplica nada ni cambia archivos si los datos son iguales.
- Se puede disparar a mano desde GitHub (botón "Run workflow").
- Límites de la API y reintentos: un fallo temporal reintenta; un fallo sostenido deja el último dato bueno y marca la fuente como atrasada.

### 6. Foto diaria de la carrera

Una vez al día (la corrida de la mañana), el pipeline añade un registro por candidato: fecha, WAR, probabilidad, puesto y las 4 a 6 métricas del tablero. Formato: un archivo por temporada y premio (por ejemplo `web/public/data/race/2027_mvp.json`), con una entrada nueva por día, no un archivo por día. Con eso se dibuja el gráfico de la carrera (probabilidad contra fecha por jugador, ya hay `racecharts.tsx` para hacerlo en D3). Retención: se guardan todas las fotos de la temporada; al empezar otra temporada, la anterior queda archivada como `race/2026_*.json` y no crece más. Tamaño estimado: unas decenas de KB por temporada, se verifica al construir.

### 7. Estados del portal según el calendario

| Cuándo | Qué muestra la portada |
|---|---|
| Antes de abrir la temporada | Resultados oficiales del año pasado y cuenta regresiva a la apertura. Sin tablero. |
| Primeras semanas (menos de unos 40 juegos) | El orden por números, con la etiqueta "muestra pequeña" y sin porcentajes. |
| En temporada | Tablero completo con probabilidades. |
| Cierre de temporada regular y postemporada | Tablero con probabilidades finales y el aviso "los premios se anuncian en noviembre". |
| Premios anunciados | Resultados oficiales (`/resultados`) arriba, con el tablero final como "así llegaron al cierre". |
| Entre premios y apertura | Igual que el anterior; el pipeline baja a una vez por semana o se apaga. |

El estado lo decide un campo de los datos (`phase`) que calcula el pipeline según la fecha y los resultados de la BBWAA, no el front-end por su cuenta.

### 8. Página "Cómo se calcula"

Una página en español que explica sin tecnicismos, para un aficionado: qué es la probabilidad, con qué se calculó (20 premios, 2016 a 2025), qué pesa más (WAR, playoffs, jonrones), qué no sabe el modelo (lesiones recientes, narrativa del voto, un final de temporada espectacular), y cuánto se equivocó al probarlo con premios ya entregados. Sin esa honestidad el porcentaje pierde credibilidad. Reemplaza o amplía la página Metodología actual; no se crea una paralela.

### 9. Fallos, alertas y datos viejos (aplicando el manual de pre-producción)

- **Retención y tamaño:** las fotos diarias son un archivo por temporada (ver sección 6), con tamaño medido; no hay una tabla que crezca sin control.
- **Alerta cuando se rompe:** si el workflow falla, GitHub ya manda un correo de fallo; además, cada fuente guarda su fecha de último éxito en `web/public/data/status.json`, y la portada muestra un aviso discreto "datos de [fuente] atrasados" cuando alguna lleva más de un umbral sin actualizarse (24 horas para la API, 36 para bWAR).
- **Una fuente cae, el tablero sigue:** si falla Firecrawl, el tablero se calcula con el último bWAR y el fWAR actual, y lo dice. Si falla la API de MLB, se muestra el último dato bueno con su hora real, no la de hoy.
- **Salud verificable:** el estado `ok | atrasado | caído` por fuente se calcula en cada corrida; el workflow falla en rojo si cae una fuente crítica, para que no pase sin que nadie se entere.
- **Cero estado local:** nada depende de la máquina del dueño; todo vive en el repo y en GitHub Actions.
- **Alertas probadas:** se simula una caída (apuntar a una URL falsa) y se comprueba que el aviso aparece en la portada y que el workflow queda en rojo.
- Las llaves (Firecrawl) se guardan como secretos del repo. Se anota en el `CLAUDE.md` del proyecto qué secretos existen y dónde viven.

## Verificación

- **Prueba contra el pasado (backtest).** Con las votaciones de 2016 a 2025 (MVP) y 2016 a 2025 (Cy Young), medir con validación dejando un año afuera: cuántas veces el líder del modelo es el ganador real, el puesto promedio del ganador en el ranking del modelo, el error de las probabilidades (Brier) y si las probabilidades están calibradas (de los que el modelo dio 30 a 40 %, ganan 30 a 40 %). Resultados publicados en la página "Cómo se calcula", los buenos y los malos.
- **Replay de 2026.** Correr el pipeline reconstruyendo el estado a varias fechas de 2026 (si la API lo permite) y comprobar que el tablero, la línea "por qué" y el aviso de muestra pequeña se comportan como se espera. Contra el resultado real: ganadores 4 de 4, orden exacto conocido.
- **Pruebas unitarias** de la conversión porcentaje a probabilidad (suma 100 %, topes, orden estable) y de las plantillas de "por qué" (concordancia, sin redundancias).
- **Medición de interfaz** en el navegador a 390, 1024, 1366, 1536 y 1920 px, sin huecos, sin desbordes, sin elementos superpuestos ni duplicados.
- `npm test && npm run build` en verde y la auditoría de texto sin hallazgos.

## Qué pasa si el modelo no pasa la prueba

Si en el backtest el modelo no es claramente mejor que el orden simple por WAR (por ejemplo no acierta al ganador más veces que el líder de WAR, que ganó 12 de 20 en MVP y 13 de 20 en Cy Young), no se publica el porcentaje. La portada mostraría el orden por puntaje compuesto (enfoque B) con la misma estructura de tablero, y "Cómo se calcula" diría qué se probó y por qué no se mostró probabilidad. La estructura visual no cambia; solo desaparece el número que no se puede defender.

## Orden de construcción (mis decisiones)

1. **Averiguar** si el WAR por fecha existe en la API de MLB (decide cuánto se puede probar a mitad de temporada) y fijar la fuente del WAR en vivo.
2. **Modelo y prueba:** reentrenar con las variables acordadas, convertir a probabilidades, hacer el backtest y decidir si se publica el porcentaje.
3. **Selección automática de candidatos** y generación de la línea "por qué".
4. **Portada nueva** con el tablero, estados del calendario y aviso de datos atrasados.
5. **Automatización** con GitHub Actions, `status.json` y fotos diarias.
6. **Gráfico de la carrera en el tiempo** y página "Cómo se calcula".

## Decisiones tomadas por mí (para que el dueño las revise)

- El tablero muestra los puestos 1 a 5 y una fila corta de 6 a 8 (el pedido fue "quién lidera y quiénes van detrás").
- Porcentajes enteros, topes de 1 % y 99 %, y sin porcentajes antes de unos 40 juegos.
- El WAR en vivo es bWAR de Baseball Reference vía Firecrawl, una vez al día, con el fWAR de la API de MLB entre actualizaciones.
- Frecuencia de actualización: cada 3 horas en horario de juego y una vez por la mañana el resto del tiempo; bWAR una vez al día; fuera de temporada, semanal o apagado.
- La conversión a probabilidad se hace por simulación con el ruido observado en los residuos históricos.
- Las fotos diarias van en un archivo por temporada y premio, no un archivo por día.
- Si falla el modelo en la prueba, el tablero se publica con el orden simple y sin porcentaje.

### Respuestas del dueño tras la revisión del constructor

- **Firecrawl: sí, con su llave.** El WAR en vivo es bWAR de Baseball Reference vía Firecrawl, una vez al día, desde GitHub Actions. El dueño agrega `FIRECRAWL_API_KEY` como secreto del repo (el constructor lo pide cuando llegue ese paso, nunca se escribe en el código). Si se acaban los créditos o falla, el tablero sigue con el último bWAR más el fWAR actual y marca la fuente como atrasada. Se anota en el `CLAUDE.md` del proyecto qué secretos existen.
- **Mitad de temporada: porcentajes con aviso.** Si no se puede reconstruir el WAR de fechas pasadas, los porcentajes de temporada se muestran con una etiqueta visible ("estimación, aún sin validar a mitad de temporada") hasta que las fotos diarias de 2027 permitan validarlos. La etiqueta se retira solo cuando "Cómo se calcula" publique esa validación.

### Decisiones añadidas tras la revisión del constructor (mis decisiones)

- **Barra mínima para publicar porcentajes.** Con validación dejando un año afuera, el modelo se publica solo si cumple las tres: (1) su líder acierta al ganador real al menos tantas veces como el líder de WAR (12 de 20 en MVP, 13 de 20 en Cy Young, contando las dos ligas por año); (2) su error de probabilidad (Brier) es menor que el de un modelo base que solo usa WAR; (3) las probabilidades están calibradas a grandes rasgos (por ejemplo, los grupos de 10 a 30 %, 30 a 50 % y más de 50 % ganan dentro de unos 15 puntos de lo que el modelo dijo). Con 20 premios por tipo la prueba es ruidosa, por eso se reportan también los intervalos y se dice en "Cómo se calcula".
- **Fuentes críticas.** Solo la API de MLB es crítica: si cae más de 24 horas, el workflow termina en rojo y la portada muestra el aviso. Savant y Firecrawl (bWAR) degradan: se usa el último dato bueno, se marca como atrasado y el workflow termina en verde con aviso en el resumen.
- **Lanzadores en el MVP.** El efecto del rol se aprende del historial y se prueba. Si aun así un lanzador sale con más de 15 % de probabilidad de MVP sin que el historial lo respalde, se aplica un tope documentado y visible en "Cómo se calcula". No se esconde.
- **Cuándo pasa a "premios anunciados".** El pipeline corre `ingest_bbwaa_results.py` semanalmente desde el 1 de noviembre. Cuando las cuatro páginas del año existen con ganador, `phase` pasa a `awards` y la portada cambia sola. Entre esa fecha y el 1 de marzo el pipeline corre una vez por semana; del 1 de marzo a la apertura, diario.
- **Despliegues de Vercel.** El plan gratuito tiene un tope diario de despliegues; el constructor verifica la cifra vigente en la documentación de Vercel antes de fijar la frecuencia. Mientras tanto: solo se hace commit si los datos cambiaron, y el tope propio es 10 commits al día en temporada. Los datos viven en el repo y se sirven con el sitio, sin servidor aparte.

## Lo que queda al constructor

- Las variables exactas del modelo (rol del jugador, ERA, K-BB% para lanzadores, etc.) y su forma, según lo que muestre el backtest.
- N y los umbrales de la selección automática de candidatos.
- La fuente de la probabilidad de playoffs en vivo (simulación propia o fuente pública).
- Cuáles 3 o 4 números clave se muestran por jugador y la redacción exacta de las plantillas de "por qué".
- El diseño visual fino del tablero dentro de las reglas de estilo del proyecto.
- Los umbrales de "datos atrasados" y el comportamiento exacto de reintentos.

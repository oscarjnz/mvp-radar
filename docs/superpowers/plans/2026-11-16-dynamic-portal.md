# MVP Radar dinámico: plan de implementación

> **Modo de ejecución elegido por el dueño (2026-11-16):** híbrido. Tareas 1, 2, 3, 4, 5 y 8 con subagente (implementador y revisor por tarea); tareas 6, 7, 9, 10, 11, 12 y 13 en modo nativo. Sin delta diario ("+2.4 puntos") hasta cerrar la Tarea 13. Orden de ejecución por dependencias: 1, 2, 3, 3b si aplica, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reemplazar la portada por un tablero de liderazgo (MVP y Cy Young, AL y NL) con probabilidad de ganar y línea "por qué", alimentado por un pipeline que se actualiza solo en GitHub Actions y guarda una foto diaria de la carrera.

**Architecture:** Un paquete Python `scripts/radar/` con módulos puros y probados (features, modelo de regresión del porcentaje de votos, simulación a probabilidad, prueba contra 2016 a 2025, probabilidad de playoffs, selección de candidatos, línea "por qué", fase del calendario). `scripts/build_board.py` los orquesta y escribe JSON estático en `web/public/data/`. Un workflow de GitHub Actions corre el pipeline por cron y hace commit solo si cambió algo; Vercel redespliega con cada push. El front-end lee `board*.json`, `status.json`, `model_report.json` y `race/*.json`.

**Tech Stack:** Python 3.12 + numpy + pytest, GitHub Actions, Vite + React 18 + TypeScript + D3 7 + vitest (ya existentes). Firecrawl REST para bWAR de Baseball Reference.

**Spec:** `docs/superpowers/specs/2026-11-16-dynamic-portal-design.md` (leerlo completo antes de empezar; este plan solo fija nombres, firmas y valores).

## Global Constraints

- Python se corre desde la raíz del repo (`python scripts/...`); pruebas con `python -m pytest scripts/tests -q`. Los scripts nuevos agregan `scripts/` a `sys.path` como los existentes.
- Porcentajes enteros con tope de 1 a 99. Sin porcentajes mientras la mediana de juegos por equipo sea menor que 40.
- Puerta para publicar porcentajes (por premio, validación dejando un año afuera, 20 votaciones): (1) aciertos del líder del modelo mayores o iguales a los del líder de WAR; (2) Brier menor que el del modelo base solo con WAR; (3) calibración dentro de 0.15 en los grupos de probabilidad con al menos 3 votaciones. Si falla, `prob` es null y el orden es por porcentaje de votos esperado.
- Durante la temporada (de 40 juegos hasta terminar la regular) los porcentajes llevan la etiqueta "estimación, aún sin validar a mitad de temporada" mientras `midseasonValidated` sea false.
- Tope de probabilidad de MVP para lanzadores: 0.15, visible en "Cómo se calcula".
- Umbrales de datos atrasados: 24 h para la API de MLB, 36 h para bWAR; solo se evalúan en las fases `early`, `season` y `postseason`.
- bWAR de Baseball Reference vía Firecrawl como máximo una vez cada 20 horas; la llave `FIRECRAWL_API_KEY` vive solo como secreto del repo.
- Cadencia: cada 3 horas en horario de juego (16:00 a 04:59 UTC), una vez al día fuera de ese horario; semanal en `awards`; diaria desde el 1 de marzo. Tope de 10 commits de datos por día.
- Estilo del portal: español, sin guion largo ni medio, sin Title Case, casi sin dos puntos ni punto y coma en texto visible, nunca "Veredicto" ni "dos vías" (se usa DH/P), nunca "hizo/hacer" con jonrones. Fotos con `headshot()` de `lib/format.ts`, siempre con enlace.
- Sin huecos ni espacios muertos: se mide en el navegador a 390, 1024, 1366, 1536 y 1920 px antes de cerrar cualquier tarea de interfaz.
- Commits en inglés semántico, sin `Co-Authored-By` ni ninguna atribución a IA (regla del dueño, prevalece sobre el harness). Nombres de archivos nuevos sin acentos. `CLAUDE.md` del proyecto está fuera de git.
- El repo es público: nada de llaves ni datos personales en archivos ni en logs.

## Review Focus

1. Jugador cambiado de equipo a mitad de temporada (filas duplicadas en la API y en BBRef): debe aparecer una sola vez, con el WAR total. Lo cubre Task 4.
2. Ohtani con filas de bateo y de pitcheo con el mismo id: una sola entrada, WAR sumado, rol DH/P. Lo cubre Task 4.
3. Temporada que aún no empieza (enero a marzo, la API devuelve listas vacías): el pipeline no se cae, la fase es `preseason` y `leagues` es null. Lo cubre Task 7.
4. Caída de una fuente: Firecrawl devuelve 402 o 429, o la API de MLB falla. El tablero sigue con el último bWAR guardado y avisa; si cae la API de MLB el proceso sale con código distinto de cero. Lo cubren Task 4 y Task 7.
5. Corrida repetida sin cambios: el JSON queda idéntico byte a byte (sin `generatedAt` nuevo) para que no haya commit ni despliegue. Lo cubre Task 7.

---

### Task 1: Averiguar si existe WAR por fecha (spike con decisión)

**Files:**
- Create: `scripts/probe_war_by_date.py`
- Create: `docs/superpowers/notes/war-by-date.md`

**Interfaces:**
- Produces: la nota fija cuatro hechos que usan Task 3b y Task 13: `sabermetricsDateRange: yes|no`, `standingsByDate: yes|no`, `seasonsEndpoint: yes|no` (`/api/v1/seasons/{year}?sportId=1` con `regularSeasonStartDate`, `regularSeasonEndDate`) y el formato de la columna `WAR` en las tablas de BBRef.

- [ ] **Step 1: Escribir `probe_war_by_date.py`** que pida a `statsapi.mlb.com/api/v1/stats` el grupo `sabermetrics` (hitting y pitching) de 2025 con `startDate=2025-03-01&endDate=2025-06-01` y con `endDate=2025-09-28`, y compare el WAR de un mismo jugador (el id de Aaron Judge, 592450). También `standings?leagueId=103,104&season=2025&date=2025-06-01` y `seasons/2026?sportId=1`. Imprime sí o no por cada uno. La prueba de `sabermetricsDateRange` es estricta: es `yes` solo si el WAR con `endDate=2025-06-01` es mayor que 0 y estrictamente menor que el WAR con `endDate=2025-09-28` para el mismo jugador; si la respuesta viene vacía, ignora el filtro (mismo valor en ambas fechas) o da un error, es `no`. Probar también `stats=byDateRange` con `group=sabermetrics` y anotar cuál de las dos formas funciona.
- [ ] **Step 2: Correrlo** (`python scripts/probe_war_by_date.py`). Resultado esperado: un renglón por hecho con yes o no; si la API rechaza `startDate` en `sabermetrics` o devuelve el WAR de toda la temporada en ambas fechas, es `no`.
- [ ] **Step 3: Escribir la nota** con los cuatro hechos, el comando y la salida resumida. Si `sabermetricsDateRange` es `no`, anotar que Task 3b se omite y que los porcentajes de temporada quedan con la etiqueta de "sin validar".
- [ ] **Step 4: Commit** `git add scripts/probe_war_by_date.py docs/superpowers/notes/war-by-date.md && git commit -m "docs: record whether MLB API exposes WAR and standings by date"`.

### Task 2: Features y modelo de probabilidad

**Files:**
- Create: `scripts/requirements.txt` (`numpy`, `pytest`, `tzdata`)
- Create: `scripts/radar/__init__.py`, `scripts/radar/features.py`, `scripts/radar/model.py`
- Modify: `scripts/build_history.py` y `scripts/build_history_cy.py` (al final de `main()` escribir la lista `flat` completa, es decir todos los votados de cada boleta y no solo los 10 primeros, en `data/history_rows_mvp.json` y `data/history_rows_cy.json`, con los campos `year, lg, share, war, playoffs, hr, role, era, wins, id, name`; versionar ambos archivos)
- Create: `scripts/tests/conftest.py` (inserta `scripts/` en `sys.path`), `scripts/tests/test_model.py`

**Interfaces:**
- Produces (`features.py`):
  - `@dataclass Row`: `year:int, lg:str, war:float, playoffs:float, hr:float, role:str ('hitter'|'pitcher'|'twoway'), era:float|None, wins:float|None, share:float|None, id:int|None, name:str`.
  - `FEATURES: dict[str, list[str]]` con `mvp = ['const','war_z','playoffs','hr10','pitcher']` y `cy = ['const','war_z','era_z','wins5','playoffs']`.
  - `load_history_rows(award:str, data_dir:Path) -> list[Row]` lee `data/history_rows_mvp.json` o `data/history_rows_cy.json` (todos los votados de 2016 a 2025, la misma población con la que se ajustó la regresión de `history.json`); `share` va de 0 a 1; `playoffs` es 1.0 o 0.0; `wins` de 2020 ya viene escalado por `162/60`.
  - `Z_POOL = {'mvp': 22, 'cy': 10}`: tamaño típico del grupo de votados por boleta (verificar la mediana real con los datos y corregir el valor si difiere). En vivo, `z_ref` es el grupo de los `Z_POOL[award]` candidatos con más WAR de la liga, que es el equivalente del grupo de votados.
  - `design_matrix(rows:list[Row], award:str, z_ref:list[Row]|None=None) -> np.ndarray`: `war_z` y `era_z` se calculan por (año, liga) con media y desviación del grupo `z_ref` (por defecto, el propio `rows`); `era_z` es positivo cuando la efectividad es mejor; `hr10 = hr/10`; `pitcher = 1.0` solo para `role == 'pitcher'` (DH/P cuenta como bateador); `wins5 = wins/5`.
- Produces (`model.py`):
  - `@dataclass Model`: `award:str, beta:np.ndarray, sigma:float, features:list[str]`.
  - `fit(rows:list[Row], award:str) -> Model` (mínimos cuadrados con `np.linalg.lstsq`; `sigma` es la desviación de los residuos).
  - `predict_share(model:Model, rows:list[Row], z_ref:list[Row]|None=None) -> np.ndarray`.
  - `win_probabilities(shares:np.ndarray, sigma:float, n_sims:int=20000, seed:int=7) -> np.ndarray` (suma 1.0; ruido normal independiente por candidato; conteo de primeros lugares; determinista por la semilla).
  - `cap_pitchers(probs:np.ndarray, roles:list[str], cap:float=0.15) -> tuple[np.ndarray, list[bool]]` (recorta a los lanzadores sobre el tope y reparte el exceso proporcionalmente entre los demás; la lista marca los recortados).

- [ ] **Step 1: Instalar y escribir las pruebas.** `pip install -r scripts/requirements.txt`. En `test_model.py`:
  - `test_history_rows_count`: `len(load_history_rows('mvp', data_dir))` es igual a `regression.n` de `web/public/data/history.json` (`summary.regression.n`) y para `'cy'` igual al de `history_cy.json`.
  - `test_fit_reproduces_known_coefficients`: `fit(mvp_rows,'mvp')` sobre las filas históricas da un coeficiente de `war_z` entre 0.14 y 0.20 (el de `history.json` es 0.168) y `1 - ss_res/ss_tot` mayor que 0.55.
  - `test_probabilities_sum_to_one_and_order`: `win_probabilities(np.array([.5,.3,.1]), 0.05)` suma 1.0 con tolerancia 1e-9 y su orden de mayor a menor es 0,1,2.
  - `test_probabilities_deterministic`: dos llamadas iguales devuelven arrays idénticos.
  - `test_cap_pitchers`: con `probs=[.4,.5,.1]`, `roles=['hitter','pitcher','hitter']` y `cap=0.15`, el resultado en la posición 1 es 0.15, suma 1.0 y la lista de recortados es `[False, True, False]`.
  - `test_z_ref_changes_scores`: la misma fila con `z_ref` distinto produce un `war_z` distinto.
- [ ] **Step 2: Correr y verificar que falla** (`python -m pytest scripts/tests/test_model.py -q`): falla por módulo inexistente.
- [ ] **Step 3: Implementar `features.py` y `model.py`** con las firmas de arriba. Mantener la lógica de `build_history.py` líneas 206 a 225 como referencia del cálculo de `war_z`.
- [ ] **Step 4: Correr las pruebas.** Resultado esperado: 6 passed.
- [ ] **Step 5: Commit** `git add scripts/radar scripts/tests scripts/requirements.txt && git commit -m "feat: add vote-share model and win probability simulation"`.

### Task 3: Prueba contra el pasado y puerta de publicación

**Files:**
- Create: `scripts/radar/backtest.py`, `scripts/tests/test_backtest.py`
- Create (salida): `web/public/data/model_report.json`

**Interfaces:**
- Consumes: `load_history_rows`, `fit`, `predict_share`, `win_probabilities` de Task 2. El ganador de cada votación es la fila de mayor `share`; se predice para todos los votados de la votación.
- Produces:
  - `leave_one_year_out(award:str, rows:list[Row], features_subset:list[str]|None=None) -> dict` con claves `contests:int, modelHits:int, warLeaderHits:int, meanWinnerRank:float, brier:float, calibration:list[{lo,hi,n,predicted,observed}]`. Una votación es un (año, liga); el ganador es el de mayor `share`; el modelo se ajusta con los demás años (ambas ligas) y predice las dos ligas del año dejado afuera; Brier es la suma de (p - y)^2 sobre todos los votados de la votación, promediada entre votaciones; grupos de calibración `[0.10,0.30)`, `[0.30,0.50)`, `[0.50,1.0]`.
  - `baseline_war_only(award, rows) -> dict` mismo formato usando solo `const` y `war_z`.
  - `evaluate_gate(model_metrics:dict, baseline:dict) -> dict` con `{hits:bool, brier:bool, calibration:bool, passed:bool}` aplicando las tres condiciones de Global Constraints (grupos con `n < 3` se ignoran).
  - `build_report(data_dir:Path) -> dict` y `main()`: escribe `model_report.json` con la forma `{ "mvp": Report, "cy": Report }`, donde `Report = {contests, modelHits, warLeaderHits, meanWinnerRank, brier, baselineBrier, calibration, gate:{hits,brier,calibration,passed}, publishPercent:bool, midseasonValidated:false, sigma, coefs:[{label,value}], generatedAt}`. Los `coefs` salen del ajuste con todos los años.

- [ ] **Step 1: Pruebas** en `test_backtest.py`:
  - `test_contest_count`: `leave_one_year_out('mvp', rows)['contests'] == 20`.
  - `test_war_leader_hits_matches_history`: `warLeaderHits` del MVP está entre 10 y 14 (el resumen del proyecto dice 12 de 20) y el del Cy Young entre 11 y 15 (dice 13 de 20).
  - `test_gate_requires_all_three`: `evaluate_gate` con aciertos menores que el líder de WAR da `passed False` aunque Brier y calibración pasen; con `n < 3` en un grupo, ese grupo no cuenta.
  - `test_report_shape`: `build_report` contiene `mvp` y `cy`, y cada uno tiene `publishPercent` booleano y `midseasonValidated == False`.
- [ ] **Step 2: Correr y verificar que falla.**
- [ ] **Step 3: Implementar `backtest.py`.** Generar el archivo con `python scripts/radar/backtest.py` (el módulo se puede invocar como script).
- [ ] **Step 4: Correr las pruebas y el script.** Resultado esperado: pruebas verdes y `model_report.json` creado. Leer sus números: si `publishPercent` es false para algún premio, **no ajustar el modelo para forzarlo**; anotar el resultado en `docs/superpowers/notes/backtest-results.md` y continuar (Task 7 ya tiene el respaldo por orden). Si el MVP muestra lanzadores con probabilidad alta sin respaldo histórico, el tope de Task 2 se queda como regla y se documenta.
- [ ] **Step 5: Commit** con `web/public/data/model_report.json` y la nota: `feat: add leave-one-year-out backtest and publication gate`.

### Task 3b (condicional): prueba a mitad de temporada

Ejecutar solo si la nota de Task 1 dice `sabermetricsDateRange: yes` y `standingsByDate: yes`. Si no, saltar y dejar `midseasonValidated` en false.

**Files:**
- Create: `scripts/radar/backtest_midseason.py`, `scripts/tests/test_backtest_midseason.py`
- Modify: `scripts/radar/backtest.py` (`build_report` incorpora el resultado)

**Interfaces:**
- Produces: `midseason_hits(award:str, asof_mmdd:str, years:range) -> {asof, contests, hits, warLeaderHits, brier}` que reconstruye, para cada año y fecha (`06-01`, `07-15`, `08-15`, `09-01`), el WAR acumulado (fWAR de `sabermetrics` con `startDate`/`endDate`), la tabla de posiciones de esa fecha y las probabilidades de playoffs de Task 5 (usar `playoff_probabilities`), y compara el líder del modelo con el ganador real. `build_report` agrega `midseason:[...]` y pone `midseasonValidated = True` solo si en al menos 3 de las 4 fechas los aciertos del modelo son mayores o iguales que los del líder de WAR de esa fecha para ambos premios.

- [ ] **Step 1:** Prueba `test_midseason_shape` con una respuesta de API simulada (archivos de muestra en `scripts/tests/fixtures/`): devuelve las claves indicadas y `contests == 2` para un solo año.
- [ ] **Step 2:** Verificar que falla. **Step 3:** Implementar; guardar las respuestas de la API en `data/raw/midseason/` (ignorado por git) para no repetir descargas. **Step 4:** Pruebas verdes y ejecutar contra 2016 a 2025. **Step 5:** Commit `feat: add mid-season backtest for the probability model`.

### Task 4: Datos en vivo y bWAR

**Files:**
- Create: `scripts/radar/fetch_live.py`, `scripts/radar/bwar.py`, `scripts/radar/live_pool.py`
- Create: `scripts/tests/test_live_pool.py`, `scripts/tests/test_bwar.py`, `scripts/tests/fixtures/` (recortes pequeños de `data/raw/mlb_hitting_sabermetrics.json`, `mlb_pitching_sabermetrics.json`, `mlb_hitting_season.json`, `mlb_pitching_season.json`, `mlb_standings.json` y `bbref_2026_value_*.html` de 2026, con jugadores cambiados de equipo y a Ohtani)
- Create (salida versionada): `data/live/bwar_<season>.json`

**Interfaces:**
- Produces (`fetch_live.py`):
  - `class SourceError(Exception)`.
  - `fetch_mlb(season:int, out_dir:Path) -> None` descarga a `out_dir` los mismos cinco archivos de `fetch_sources.py` (hitting y pitching en `season` y `sabermetrics`, más `mlb_standings.json`, `mlb_teams.json` y `mlb_seasons.json` desde `/api/v1/seasons/{season}?sportId=1`). Reutiliza `http()` de `fetch_sources.py`; si falla después de los reintentos lanza `SourceError`.
- Produces (`bwar.py`):
  - `fetch_bbref_html(url:str, api_key:str) -> str` hace POST a `https://api.firecrawl.dev/v1/scrape` con `{"url": url, "formats": ["rawHtml"], "maxAge": 0}` (sin `maxAge: 0` Firecrawl puede devolver una copia en caché de hasta 2 días y el bWAR "de hoy" saldría viejo) y encabezado `Authorization: Bearer`; devuelve `data.rawHtml`. HTTP 402 o 429 lanza `SourceError`.
  - `parse_value_tables(batting_html:str, pitching_html:str) -> list[dict]` con `{name, team, lg, war}` usando `grab()` de `ingest_bbref_2026.py` (tablas `players_value_batting` y `players_value_pitching`; la columna `WAR` se confirma en `data/raw/bbref_2026_value_*.html`). Para jugadores con varias filas elige la fila `TOT` o `2TM`/`3TM`, y si no existe suma.
  - `refresh_bwar(season:int, pool:list, fetch=fetch_bbref_html, api_key:str|None=None, now:datetime|None=None) -> dict` devuelve `{season, fetchedAt, players:{"<mlbId>":{bwar, fwarAtFetch}}}` cruzando por `(norm(name), team)` con respaldo por `norm(name)` único. Páginas: `https://www.baseball-reference.com/leagues/majors/{season}-value-batting.shtml` y `...-value-pitching.shtml`.
  - `load_cached_bwar(season:int) -> dict|None` y `save_bwar(data:dict) -> None` sobre `data/live/bwar_<season>.json`.
  - `effective_war(c:Cand, cache:dict|None) -> tuple[float,str]` devuelve `(war, source)` con source `'bwar'` si el bWAR es de hoy, `'bwar+fwar'` si usa el último bWAR más (fWAR actual menos `fwarAtFetch`), `'fwar'` si no hay caché.
- Produces (`live_pool.py`):
  - `@dataclass Cand`: `id, name, team, teamId, lg, role, pos, fwar, bwar|None, hr, sb, ops, obp, wrc_plus, pa, era, whip, so, ip, w, l, team_w, team_l, team_rs, team_ra, team_div`.
  - `load_live_pool(season:int, raw_dir:Path) -> list[Cand]`: une los cinco archivos por id. Un jugador con varias filas (cambio de equipo) se une en una sola con el equipo más reciente y las estadísticas totales; si el mismo id aparece en bateo y pitcheo, una sola `Cand` con rol `twoway`, `fwar` sumado y estadísticas de ambos lados.
  - `qualified(c:Cand, team_games:int) -> bool` (3.1 PA por juego de equipo para bateadores, 1.0 IP por juego para lanzadores).

- [ ] **Step 1: Pruebas.**
  - `test_traded_player_single_entry`: con el fixture, un jugador con dos equipos aparece una vez y su `pa` es la suma.
  - `test_twoway_merged`: Ohtani (id 660271) aparece una vez, `role == 'twoway'` y `fwar` es la suma de ambos lados.
  - `test_qualified_scales_with_games`: con 81 juegos de equipo, 251 PA califica y 250 no; con 162, 502 califica.
  - `test_parse_value_tables_picks_tot`: en el fixture, un jugador con filas `TOT` y por equipo devuelve una sola fila con el WAR de `TOT`.
  - `test_refresh_bwar_failure_keeps_cache`: con `fetch` que lanza `SourceError`, `refresh_bwar` relanza y no modifica el archivo de caché.
  - `test_effective_war_blends`: con `bwar=5.0`, `fwarAtFetch=4.0`, `fwar` actual 4.6, devuelve `(5.6, 'bwar+fwar')` (tolerancia 1e-9).
- [ ] **Step 2: Verificar que falla. Step 3: Implementar. Step 4: Pruebas verdes.**
- [ ] **Step 5: Descargar de verdad 2026 una vez** (`MVP_RADAR_SEASON` no se usa aquí; la temporada se pasa por argumento): `python -c "from radar.fetch_live import fetch_mlb; ..."` hacia `data/raw/live_2026/`, y confirmar que `load_live_pool(2026, ...)` devuelve candidatos con `Cand.name == 'Yordan Alvarez'` y `fwar` cercano a 6.8. Para bWAR de 2026 reutilizar los HTML locales (`data/raw/bbref_2026_value_*.html`) pasando `fetch` que los lea del disco; guardar `data/live/bwar_2026.json`.
- [ ] **Step 6: Commit** `feat: add live MLB data fetch, bWAR refresh via Firecrawl and merged candidate pool`.

### Task 5: Probabilidad de playoffs y selección automática de candidatos

**Files:**
- Create: `scripts/radar/playoffs.py`, `scripts/radar/select.py`, `scripts/tests/test_playoffs.py`, `scripts/tests/test_select.py`

**Interfaces:**
- Consumes: `Cand`, `qualified` (Task 4).
- Produces:
  - `playoff_probabilities(teams:list[dict], season_games:int=162, n_sims:int=2000, seed:int=11) -> dict[int,float]`. Cada `team` tiene `id, lg, div, w, l, rs, ra`. La fuerza de cada equipo es el porcentaje pitagórico (`rs^1.83/(rs^1.83+ra^1.83)`) regresado hacia .500 con peso `g/(g+80)` (`g = w+l`); se simulan los juegos restantes de cada equipo como binomiales independientes; clasifican los 3 campeones de división de cada liga (por victorias, desempate al azar) y los 3 mejores restantes. Con `g == season_games` el resultado es 1.0 o 0.0.
  - `select_candidates(pool:list[Cand], award:str, team_games:int, top_war:int=12, extra_rank:int=3) -> dict[str,list[Cand]]` (claves `AL`, `NL`): por liga, los `top_war` de mayor WAR efectivo (en `mvp` bateadores, lanzadores y DH/P juntos; en `cy` solo lanzadores y DH/P) más cualquier calificado entre los 3 primeros de la liga en wRC+, HR, SB u OPS (bateadores) o ERA, SO u W (lanzadores). Orden determinista por `(-war, id)`.

- [ ] **Step 1: Pruebas.**
  - `test_playoffs_sum_and_bounds`: con 30 equipos sintéticos a mitad de temporada, cada probabilidad está en [0,1] y la suma por liga es 6.0 con tolerancia 0.05.
  - `test_playoffs_final_is_binary`: con `w+l == 162`, todas las probabilidades son 0.0 o 1.0 y suman 6 por liga.
  - `test_better_team_higher_prob`: un equipo con diferencial de +150 tiene mayor probabilidad que uno de -150 en la misma división.
  - `test_select_contains_2026_voted_players` (se salta si falta el archivo): con el pool de 2026 de Task 4 y `results_2026.json`, todo jugador MVP con puesto de 1 a 10 y todo Cy Young con puesto de 1 a 5 de cada liga está en la selección.
  - `test_select_cy_excludes_hitters`: en `cy`, ninguna `Cand` tiene `role == 'hitter'`.
- [ ] **Step 2: Verificar que falla. Step 3: Implementar. Step 4: Pruebas verdes.** Si `test_select_contains_2026_voted_players` falla, subir `top_war` o `extra_rank` hasta pasar y anotar el valor final en el docstring de `select_candidates`.
- [ ] **Step 5: Commit** `feat: add playoff odds simulation and automatic candidate selection`.

### Task 6: Línea "por qué" y números clave

**Files:**
- Create: `scripts/radar/why.py`, `scripts/tests/test_why.py`

**Interfaces:**
- Consumes: `Cand` (Task 4).
- Produces:
  - `league_ranks(pool:list[Cand], team_games:int) -> dict[int, dict[str,int]]`: puesto (1 es el mejor) de cada candidato dentro de su liga entre los calificados, por métrica: bateadores `war, wrc_plus, ops, obp, hr, sb`; lanzadores `war, era, whip, so, ip`. `era` y `whip` ordenan de menor a mayor.
  - `key_stats(c:Cand, ranks:dict[str,int], effective_war:float, n:int=4) -> list[dict]`: elementos `{key,label,value,leagueRank}` con `value` ya formateado (`6.8`, `181`, `.432`, `45`, `1.95`); toma las `n` métricas con mejor puesto del rol del jugador y rompe empates con este orden de peso: WAR, wRC+, OPS, HR, SB, OBP para bateadores y WAR, ERA, SO, IP, WHIP para lanzadores. El WAR siempre se incluye.
  - `why_line(c:Cand, ranks:dict[str,int], runner_up:Cand|None, leader:Cand, playoff_prob:float, effective:dict[int,float]) -> str`: de uno a tres hechos unidos con `, ` y ` y `, sin dos puntos ni guion largo. Hechos posibles, en este orden de prioridad: (1) mejor puesto de liga si es 3 o menor (`líder de la liga en wRC+` si es 1, `2.º de la liga en OPS`); (2) si es el líder y le lleva al segundo 0.3 de WAR o más, `le lleva {x:.1f} de WAR a {apellido}`; si es de los que siguen y está a 0.3 o más del líder, `está a {x:.1f} de WAR de {apellido}`; (3) contexto del equipo: probabilidad de playoffs 0.9 o más, `su equipo ya está en la pelea de playoffs`; 0.1 o menos, `su equipo quedó fuera de la pelea`; en medio, `su equipo todavía pelea por los playoffs`.

- [ ] **Step 1: Pruebas** (fixtures `Cand` armados a mano):
  - `test_why_leader_with_margin`: líder con wRC+ en puesto 1, 0.8 de WAR sobre el segundo (apellido "Witt") y equipo con prob 0.95 devuelve exactamente `líder de la liga en wRC+, le lleva 0.8 de WAR a Witt y su equipo ya está en la pelea de playoffs`.
  - `test_why_chaser_gap`: un perseguidor a 1.2 de WAR del líder (apellido "Alvarez") con puesto 2 en OPS y prob 0.05 devuelve `2.º de la liga en OPS, está a 1.2 de WAR de Alvarez y su equipo quedó fuera de la pelea`.
  - `test_why_no_forbidden_punctuation`: para 200 combinaciones sintéticas, ninguna línea contiene `:`, `;`, `—`, `–` ni la palabra `hizo`.
  - `test_key_stats_always_has_war_and_n_items`: devuelve 4 elementos y uno tiene `key == 'war'`.
  - `test_ranks_era_ascending`: con ERA 1.95 y 2.40 el de 1.95 tiene puesto 1.
  - `test_ranks_exclude_unqualified`: un jugador con 100 PA no recibe puesto.
- [ ] **Step 2: Verificar que falla. Step 3: Implementar. Step 4: Pruebas verdes.**
- [ ] **Step 5: Commit** `feat: generate why-lines and key stats from league ranks`.

### Task 7: Fase, tablero, foto diaria y estado

**Files:**
- Create: `scripts/radar/phase.py`, `scripts/radar/snapshots.py`, `scripts/radar/status.py`, `scripts/radar/cadence.py`, `scripts/build_board.py`
- Create: `scripts/tests/test_phase.py`, `scripts/tests/test_board.py`, `scripts/tests/test_cadence.py`
- Create (salidas): `web/public/data/board.json`, `board_cy.json`, `status.json`, `race/<season>_mvp.json`, `race/<season>_cy.json`, `data/live/pool_<season>.json`

**Interfaces:**
- Consumes: Tasks 2 a 6.
- Produces:
  - `compute_phase(today:date, reg_start:date|None, reg_end:date|None, team_games_median:int, awards_announced:bool) -> str` con valores `preseason | early | season | postseason | awards`. `awards` si `awards_announced`; `preseason` si no hay fechas o `today < reg_start`; `early` entre inicio y fin con mediana de juegos menor que 40; `season` con 40 o más; `postseason` después de `reg_end`.
  - `percent_mode(phase:str, gate_passed:bool, midseason_validated:bool, season_complete:bool) -> str` con valores `shown | unvalidated | hidden`: `hidden` si la puerta no pasó o la fase es `preseason` o `early`; `shown` si `season_complete` o `midseason_validated`; en otro caso `unvalidated`.
  - `round_percent(p:float) -> int` (redondeo a entero con tope 1 a 99).
  - `should_run(now_utc:datetime, phase:str, last_success_utc:datetime|None) -> bool` según la cadencia de Global Constraints (horas de juego 16 a 23 y 0 a 4 UTC corren siempre; fuera de ellas solo si la última corrida exitosa tiene 20 horas o más; `awards`: 7 días o más; `preseason` antes del 1 de marzo: 7 días o más, desde el 1 de marzo: 20 horas o más).
  - `upsert_day(race:dict, date_et:str, payload:dict) -> dict` agrega o reemplaza la entrada del día (fecha de `America/New_York`) en `race['days']`, ordenadas por fecha.
  - `status` (`status.py`): `build_status(prev:dict|None, sources:dict, now:datetime) -> dict` donde cada fuente es `{state:'ok'|'stale'|'down', lastSuccess:ISO}`; devuelve `prev` sin cambios si no hubo transición y el `lastSuccess` guardado tiene menos de 12 horas.
  - `build_board.py` CLI: `python scripts/build_board.py --season 2027 [--today YYYY-MM-DD] [--raw-dir PATH] [--offline-bwar] [--games-override N]` (la última opción fuerza la mediana de juegos por equipo y existe solo para pruebas). Escribe los archivos de salida solo si el contenido (sin `generatedAt`) cambió; si no cambió, no toca nada. Código de salida 2 si cae la API de MLB (`SourceError` en `fetch_mlb`), 0 en cualquier otro caso (Firecrawl caído solo marca `bwar.state = 'stale'`).
  - Esquema de `board.json` / `board_cy.json`: `{season:int, award:'mvp'|'cy', phase:str, percentMode:str, note:'small-sample'|'unvalidated-midseason'|'model-not-published'|null, teamGamesMedian:int, seasonComplete:bool, generatedAt:ISO, leagues: null | {AL: League, NL: League}}` con `League = {leader:Entry, chasers:Entry[] (puestos 2 a 5), watch:{id,name,team,prob|null}[] (6 a 8), lead:int|null}` y `Entry = {rank, id, name, team, teamId, role, pos, prob:int|null, share:float, warSource:'bwar'|'bwar+fwar'|'fwar', capped:bool, profile:'internal'|'external', keyStats:[{key,label,value,leagueRank}], why:str}`. `lead` es la diferencia en puntos porcentuales entre el primero y el segundo (null si no hay porcentajes). `profile` es `internal` si existe `web/public/data/players/<id>.json`.
  - Esquema de `race/<season>_<award>.json`: `{season, award, days:[{date, AL:[{id,name,rank,prob,share,war}], NL:[...]}]}` con los 8 primeros de cada liga.
  - Esquema de `status.json`: `{sources:{mlbApi:{state,lastSuccess}, bwar:{state,lastSuccess}}, generatedAt}`.

- [ ] **Step 1: Pruebas.**
  - `test_phase_boundaries`: `compute_phase(date(2027,3,1), date(2027,3,25), date(2027,9,26), 0, False) == 'preseason'`; 39 juegos de mediana dentro de fechas da `early`; 40 da `season`; fecha posterior a `reg_end` da `postseason`; con `awards_announced=True` siempre `awards`; con fechas `None` da `preseason`.
  - `test_percent_mode`: puerta fallida da `hidden` en todas las fases; `early` da `hidden`; `season` con puerta y sin validación da `unvalidated`; `season_complete=True` da `shown`.
  - `test_round_percent_caps`: 0.002 da 1, 0.999 da 99, 0.414 da 41.
  - `test_should_run_cadence`: a las 20:00 UTC en `season` con última corrida hace 3 horas, true; a las 10:00 UTC con última corrida hace 5 horas, false; a las 10:00 UTC con última corrida hace 21 horas, true; `awards` con última hace 3 días, false; hace 8 días, true.
  - `test_upsert_day_idempotent`: aplicar dos veces el mismo día deja una sola entrada; el orden es por fecha.
  - `test_board_unchanged_is_not_rewritten`: correr `build_board` dos veces sobre las mismas entradas deja el mismo `mtime` y bytes iguales en `board.json`.
  - `test_board_empty_pool_preseason`: con listas vacías devuelve `phase == 'preseason'`, `leagues is None`, sin excepción.
  - `test_board_hidden_orders_by_share`: con `percentMode == 'hidden'` todas las `prob` son null y el orden es por `share` descendente con desempate por WAR y luego id.
  - `test_board_probabilities_consistent`: con `percentMode != 'hidden'` el líder tiene la `prob` más alta de su liga y `lead` es igual a la diferencia entre las dos primeras `prob`.
  - `test_board_2026_end_of_season` (se salta si falta data): `build_board --season 2026 --today 2026-11-16 --raw-dir data/raw/live_2026 --offline-bwar` produce `phase == 'awards'` o `postseason` según `results_2026.json`, 5 entradas por liga y los textos `why` sin puntuación prohibida.
  - `test_stale_bwar_falls_back`: con `refresh_bwar` lanzando `SourceError` el tablero se genera con `warSource` `'bwar+fwar'` o `'fwar'` y `status.sources.bwar.state == 'stale'`.
- [ ] **Step 2: Verificar que falla. Step 3: Implementar.** Orden del pipeline en `build_board.py`: leer `phase` y fechas de `mlb_seasons.json`; cargar el pool; `refresh_bwar` solo si el caché tiene 20 horas o más y hay `FIRECRAWL_API_KEY`; calcular probabilidades de playoffs; `select_candidates`; ajustar el modelo con todos los años (Task 2); predecir con `z_ref` igual a los `Z_POOL[award]` candidatos con más WAR de cada liga; simular; escribir `data/live/pool_<season>.json` (lista de `Cand` como diccionarios); aplicar `cap_pitchers` solo en `mvp`; leer `model_report.json` para la puerta; armar entradas con `why.py`; escribir la foto diaria. `awards_announced` es true si existe `web/public/data/results_<season>.json` con cuatro ganadores.
- [ ] **Step 4: Pruebas verdes. Step 5: Generar los tableros de 2026** con `python scripts/build_board.py --season 2026 --today 2026-11-16 --raw-dir data/raw/live_2026 --offline-bwar` y leer el resultado: anotar en `docs/superpowers/notes/replay-2026.md` quién lidera cada liga y premio contra los ganadores oficiales, sin ajustar el modelo para que coincidan.
- [ ] **Step 6: Commit** `feat: add board builder, phase logic, daily race snapshots and source status`.

### Task 8: Resultados oficiales para cualquier temporada

**Files:**
- Modify: `scripts/build_results.py` (parametrizar por `YEAR`), `scripts/ingest_bbwaa_results.py` (sin cambios de lógica; verificar que la URL de `27-*` sigue el mismo patrón)
- Create: `scripts/tests/test_results_year.py`

**Interfaces:**
- Consumes: `data/live/pool_<year>.json` (salida de `build_board.py` en Task 7: lista de `Cand` en forma de diccionario) y `web/public/data/race/<year>_<award>.json`.
- Produces: `build_results.py <year>` funciona sin `data/pool_<year>.json` ni `candidates*.json`: las estadísticas por jugador salen del pool vivo de ese año y el puesto en el Radar (`radarRank`) sale de la última foto de `race/<year>_<award>.json`. Con `2026` conserva el comportamiento actual (verificar que `results_2026.json` queda idéntico).

- [ ] **Step 1: Pruebas.** `test_results_2026_unchanged`: la salida regenerada para 2026 es igual a la versión versionada. `test_winners_match_mlb_awards_endpoint` (usa la red; saltar si no hay conexión): para 2025, los ids de los ganadores de `https://statsapi.mlb.com/api/v1/awards/{ALMVP|NLMVP|ALCY|NLCY}/recipients?season=2025` (devuelve solo ganador, equipo y fecha, sin votos) coinciden con la primera fila de la votación leída de la BBWAA. `test_results_new_year_uses_live_pool`: con un `bbwaa_results_2099.json` y un `pool_2099.json` sintéticos, `build_results.py 2099` produce filas con `stat` no nulo y `radarRank` tomado de la última foto.
- [ ] **Step 2: Verificar que falla. Step 3: Implementar** **Step 4: Pruebas verdes. Step 5: Commit** `feat: build official results for any season from the live pool`.

### Task 9: Automatización en GitHub Actions

**Files:**
- Create: `.github/workflows/update-data.yml`, `scripts/radar/should_run_cli.py`
- Modify: `README.md` (sección corta "Actualización automática")

**Interfaces:**
- Consumes: `should_run`, `build_board.py` (código de salida 2 en caída de la API), `ingest_bbwaa_results.py`, `build_results.py`.
- Produces: workflow con `schedule: cron '0 */3 * * *'` y `workflow_dispatch`, `permissions: contents: write`, `concurrency: group: update-data`, pasos: checkout; Python 3.12 con `pip install numpy tzdata`; `should_run_cli.py` (imprime `run=true|false` a `$GITHUB_OUTPUT`, leyendo `status.json`; el botón manual siempre corre); si es `true`: `python scripts/build_board.py --season <año del día>`; desde el 1 de noviembre además `ingest_bbwaa_results.py <año>` y `build_results.py <año>`; verificar el conteo de commits de datos del día (`git log --since="00:00 UTC" --grep='^data:'`) y omitir el commit si hay 10 o más; `git add web/public/data data/live` y commit `data: update board <fecha UTC y hora>` solo si hay cambios; `git push`. `FIRECRAWL_API_KEY` se lee de `secrets` solo para el paso de `build_board.py`.

- [ ] **Step 1: Prueba local de lógica** `test_should_run_cli`: con `status.json` de muestra imprime lo esperado en los casos de Task 7.
- [ ] **Step 2: Escribir el workflow y validar la sintaxis** con `python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/update-data.yml'))"` (instalar `pyyaml` si falta) y `gh workflow list` tras el push.
- [ ] **Step 3: Verificar el límite de despliegues de Vercel** en la documentación vigente (herramienta de búsqueda de documentación de Vercel) y anotar la cifra en el comentario inicial del workflow; si la cifra es menor que 15 por día, bajar el tope de commits a la mitad de esa cifra.
- [ ] **Step 4: Pedir al dueño que agregue el secreto** `FIRECRAWL_API_KEY` en GitHub (Settings, Secrets and variables, Actions). No continuar el paso 5 sin ese secreto; no pedir la llave por el chat.
- [ ] **Step 5: Probar de verdad.** Subir el workflow, correrlo con `gh workflow run update-data.yml` y revisar con `gh run watch` que termina en verde y que, al no haber cambios, no crea commit. Luego correrlo con una URL de API inválida (variable de entorno de prueba `MVP_RADAR_API_BASE`) y comprobar que termina en rojo y que el aviso aparece al leer `status.json`.
- [ ] **Step 6: Comprobar que un commit del bot dispara un despliegue en Vercel** (usar la herramienta de despliegues de Vercel para listar el último despliegue después del commit). Si no se dispara por la autoría del commit, pedir al dueño que cree un Deploy Hook en Vercel y lo guarde como secreto `VERCEL_DEPLOY_HOOK_URL`, y agregar un paso `curl -X POST "$VERCEL_DEPLOY_HOOK_URL"` tras el push.
- [ ] **Step 7: Commit** `feat: add scheduled GitHub Actions data update with cadence, failure and commit-cap rules`.

### Task 10: Tablero en la portada

**Files:**
- Create: `web/src/lib/board.ts`, `web/src/lib/board.test.ts`, `web/src/components/Board.tsx`
- Modify: `web/src/lib/types.ts` (agregar `BoardData`, `BoardLeague`, `BoardEntry`, `KeyStat`, `StatusData`), `web/src/lib/data.ts` (`useResults(year=2026)`, exportar `useAsync` ya exportado), `web/src/pages/Home.tsx`, `web/src/styles.css`

**Interfaces:**
- Produces (`board.ts`):
  - `useBoard(): {data: BoardData|null, error: string|null}` (archivo `board${AWARDS[award].suffix}.json`, con `useAward()`; mismo patrón de `useAsync`, devuelve null mientras cambia la ruta).
  - `useStatus()` sobre `/data/status.json`.
  - `percentText(e:BoardEntry, mode:BoardData['percentMode']): string` devuelve `''` si `prob` es null o el modo es `hidden`; `'41 %'` en otro caso.
  - `noteText(note:BoardData['note']): string|null` con los textos `muestra pequeña`, `estimación, aún sin validar a mitad de temporada` y `todavía no publicamos porcentaje, el orden es por puntaje`.
  - `staleSources(status:StatusData, phase:string, nowMs:number): ('mlbApi'|'bwar')[]` según los umbrales de Global Constraints; en fases `preseason` y `awards` devuelve `[]`.
  - `ago(iso:string, nowMs:number): string` en español (`hace 12 min`, `hace 3 h`, `hace 2 días`).
- `Board.tsx`: `export default function Board({data}:{data:BoardData})`: dos columnas (`AL` y `NL`) a partir de 900 px y una sobre la otra en pantallas angostas. Cada columna: tarjeta del líder con foto (`headshot()` con enlace a `/jugador/<id>` si `profile === 'internal'`, o a `https://www.mlb.com/player/<id>` en pestaña nueva si es `external`), nombre, equipo, probabilidad grande (omitida si `''`), ventaja `+{lead} puntos sobre {apellido del segundo}` (si `lead` no es null), de 3 a 4 números clave con su puesto de liga, y la línea `why` con la etiqueta "Por qué" en versalitas sin dos puntos; filas compactas de los puestos 2 a 5 con barra de probabilidad y 2 números; fila de "Siguen en la pelea" con los puestos 6 a 8. Encima, la hora (`Datos al {ago}`) y la nota de `noteText`. Si `staleSources` no está vacío, un aviso discreto "Datos de {fuente} atrasados". Enlace "Ver la carrera completa" hacia `/carrera?liga=AL|NL`.
- `Home.tsx`: según `phase`: `preseason` y `awards` muestran el banner de resultados (los nombres salen de `useResults(board.season)`, no de texto fijo) y el tablero final con el título "Así llegaron al cierre"; `early`, `season` y `postseason` muestran el tablero como lo primero de la página. Si `leagues` es null no se renderiza el tablero (sin caja vacía). Las secciones actuales ("Favoritos de la temporada" se reemplaza por el tablero, "Secciones del portal" se conserva).

- [ ] **Step 1: Pruebas en `board.test.ts`:** `percentText` (`prob` 41 y modo `shown` da `'41 %'`; `prob` null da `''`; modo `hidden` da `''`); `noteText` para los tres valores y `null`; `staleSources` (API con `lastSuccess` hace 25 h en fase `season` devuelve `['mlbApi']`; bWAR hace 35 h devuelve `[]`, hace 37 h devuelve `['bwar']`; en fase `awards` siempre `[]`); `ago` (12 minutos, 3 horas, 2 días).
- [ ] **Step 2: Correr** `cd web && npx vitest run src/lib/board.test.ts`. Esperado: falla por módulo inexistente.
- [ ] **Step 3: Implementar** `board.ts`, `types.ts`, `Board.tsx`, `Home.tsx` y los estilos (`.board`, `.board-col`, `.leader-card`, `.chaser-row`, `.watch-row`, `.board-note`) usando las variables de color existentes en `styles.css`.
- [ ] **Step 4: Pruebas y compilación:** `cd web && npm test && npm run build`. Esperado: todo verde.
- [ ] **Step 5: Medir en el navegador** (servidor `npx vite preview --port 4173`; con la herramienta del navegador y `getBoundingClientRect` dentro de iframes) a 390, 1024, 1366, 1536 y 1920 px, con MVP y Cy Young y con los estados `hidden`, `unvalidated` y `shown` (editar temporalmente el JSON local): espacio vacío arriba del primer contenido menor que 24 px, márgenes izquierdo y derecho simétricos, ninguna tarjeta desbordando, ningún elemento superpuesto ni duplicado, columnas del mismo alto. Corregir lo que salga.
- [ ] **Step 6: Commit** `feat: replace home favorites with leadership board`.

### Task 11: Carrera en el tiempo

**Files:**
- Modify: `web/src/components/racecharts.tsx` (agregar `RaceOverTime`), `web/src/pages/Race.tsx`, `web/src/lib/board.ts` (agregar `useRace`), `web/src/lib/types.ts` (agregar `RaceData`)
- Create: `web/src/lib/race.test.ts`

**Interfaces:**
- Produces: `useRace(): {data:RaceData|null, error}` sobre `/data/race/<season>_<award>.json` (la temporada sale de `useBoard().data?.season`). `raceSeries(race:RaceData, lg:'AL'|'NL', metric:'prob'|'war'): {id:number, name:string, points:{date:string, value:number}[]}[]` (una serie por jugador que aparece en al menos un día; los días sin ese jugador no generan punto). `RaceOverTime({race, lg, metric})` dibuja con D3 líneas por jugador con etiqueta final y tooltip por fecha.
- `Race.tsx`: debajo del top 5 muestra `RaceOverTime` solo si `race.days.length >= 2`; si no, no renderiza nada (sin caja vacía). Selector entre `prob` y `war`; `prob` solo si `percentMode` no es `hidden`.

- [ ] **Step 1: Pruebas:** `raceSeries` con tres días y un jugador que falta el día 2 devuelve una serie con 2 puntos para ese jugador; con un solo día el componente no se monta (probar la función `hasRace(race): boolean` que devuelve false con menos de 2 días).
- [ ] **Step 2: Verificar que falla. Step 3: Implementar. Step 4: `npm test && npm run build` verdes.**
- [ ] **Step 5: Probar con datos sintéticos de 10 días** copiados temporalmente a `web/public/data/race/` y medir a los cinco anchos (sin desborde del SVG, etiquetas legibles); borrar los datos sintéticos.
- [ ] **Step 6: Commit** `feat: add race-over-time chart from daily snapshots`.

### Task 12: Página "Cómo se calcula"

**Files:**
- Create: `web/src/pages/HowItWorks.tsx`
- Modify: `web/src/App.tsx` (ruta `/como-se-calcula`, título y enlace en el menú), `web/src/pages/Method.tsx` (un párrafo corto que enlaza a la nueva página, sin duplicar contenido), `web/src/lib/board.ts` (`useModelReport()`), `web/src/lib/types.ts` (`ModelReport`)
- Create: `web/src/lib/model_report.test.ts`

**Interfaces:**
- Produces: `calibrationSentence(g:{lo:number,hi:number,n:number,predicted:number,observed:number}): string` en español (`Cuando el modelo dio entre 30 % y 50 %, ganó el 35 % de las veces (en 8 votaciones).`); `gateVerdict(r:ModelReport['mvp']): string` con una frase honesta de si se publican porcentajes y por qué.
- La página explica: qué es la probabilidad, de dónde sale (20 premios, 2016 a 2025), qué pesa más (coeficientes de `model_report.json` traducidos a lenguaje llano), qué no sabe el modelo (lesiones recientes, narrativa del voto, un final de temporada espectacular), el tope de 15 % para lanzadores, la etiqueta de "sin validar a mitad de temporada" y los resultados del backtest (aciertos del modelo contra el líder de WAR, Brier, calibración), los buenos y los malos. Todo número sale del JSON, nada escrito a mano.

- [ ] **Step 1: Pruebas** de las dos funciones con un reporte de muestra. **Step 2: verificar que falla. Step 3: Implementar. Step 4: `npm test && npm run build`.**
- [ ] **Step 5: Medir en el navegador** a los cinco anchos (sin huecos ni desbordes) y correr `python scripts/audit_text.py` y `python scripts/audit_text.py --hr` sobre los textos nuevos (sin hallazgos).
- [ ] **Step 6: Commit** `feat: add how-it-is-calculated page driven by the backtest report`.

### Task 13: Verificación final, despliegue y documentación

**Files:**
- Modify (fuera de git): `C:\Users\oscar\baseball\CLAUDE.md`, `C:\Users\oscar\.claude\dashboard-data\trabajo.json`
- Create: `docs/superpowers/notes/replay-2026.md` (completar con el estado final)

- [ ] **Step 1: Suite completa:** `python -m pytest scripts/tests -q` y `cd web && npm test && npm run build`. Esperado: todo verde.
- [ ] **Step 2: Auditoría de textos generados:** correr `python scripts/audit_text.py` y verificar con un script de una línea que ningún `why` de `board.json` ni `board_cy.json` contiene `:`, `;`, `—`, `–` ni `hizo`.
- [ ] **Step 3: Repetición de 2026.** Con los tableros generados en Task 7: confirmar que la portada muestra el estado `awards` con el banner y "Así llegaron al cierre", que el MVP y el Cy Young cambian con el selector sin pantalla en negro (alternar cinco veces rápido) y que cada foto abre su perfil. Si Task 3b se ejecutó, registrar la prueba a mitad de temporada y si `midseasonValidated` quedó en true; si no, confirmar que la etiqueta de "sin validar" aparece en el estado `season` (forzar con `--today 2026-07-15 --games-override 90`, agregando la opción a `build_board.py` solo para pruebas) y que el estado `early` (`--games-override 20`) no muestra porcentajes.
- [ ] **Step 4: Documentar.** En el `CLAUDE.md` del proyecto: arquitectura del pipeline, secretos existentes (`FIRECRAWL_API_KEY` y, si se creó, `VERCEL_DEPLOY_HOOK_URL`) y dónde viven, cómo correr y probar cada pieza, resultados del backtest y de la prueba de 2026, límites conocidos (el perfil de jugadores nuevos enlaza a mlb.com hasta que exista la vista única por jugador; el entrenamiento usa a todos los votados de cada boleta y en vivo el grupo de referencia del z-score son los `Z_POOL` candidatos con más WAR de la liga, diferencia que la prueba no puede medir por completo), qué falta (vista única por jugador, comparador, premios nuevos).
- [ ] **Step 5: Subir y comprobar despliegue.** `git push`; con `node ~/.claude/scripts/project-index.mjs --remote --project baseball` confirmar commit, despliegue en `success` y producción en 200; abrir `https://mvp-radar.vercel.app` y comprobar el tablero y `/como-se-calcula`.
- [ ] **Step 6: Bitácora** en `trabajo.json` (sin secretos): fecha, lo hecho y lo que falta con estado.

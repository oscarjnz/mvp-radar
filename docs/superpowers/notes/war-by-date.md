# WAR por fecha en la MLB Stats API (sonda del 2026-11-16)

Sonda: `python scripts/probe_war_by_date.py` (urllib, sin llave). Jugador de control: Aaron Judge (592450, bateo) y Tarik Skubal (669373, pitcheo), temporada 2025, rango `startDate=2025-03-01` contra `endDate=2025-06-01` y `endDate=2025-09-28`.

## Los cuatro hechos

- `sabermetricsDateRange: no`
- `standingsByDate: yes`
- `seasonsEndpoint: yes`
- Formato de la columna `WAR` en BBRef: número con un decimal (`7.2`, `-0.3`), sin signo `+`, y en las filas de los ganadores viene envuelto en HTML (`<strong>6.4</strong>` o `<strong><em>9.7</em></strong>`; en markdown de Firecrawl `**7.1**` o `**_9.8_**`), así que hay que quitar las etiquetas antes de convertir a número. No hay celdas vacías (comprobado a mano, ver abajo).

## Detalle

### sabermetricsDateRange: no

`stats=sabermetrics` acepta `startDate` y `endDate` (responde 200) pero los ignora. Devuelve el WAR de toda la temporada con cualquier fecha:

| Forma | Fecha de corte | WAR Judge | Jugadores devueltos |
|---|---|---|---|
| `stats=sabermetrics&group=hitting` | 2025-06-01 | 10.04269 | 765 |
| `stats=sabermetrics&group=hitting` | 2025-09-28 | 10.04269 | 765 |
| `stats=sabermetrics&group=pitching` (Skubal) | 2025-06-01 | 6.70775 | n/d |
| `stats=sabermetrics&group=pitching` (Skubal) | 2025-09-28 | 6.70775 | n/d |

Los 765 jugadores devueltos (dato comprobado a mano, no lo imprime el script) y el WAR son idénticos en las dos fechas, así que no cumple la prueba estricta (0 < corto < largo).

La otra forma pedida, `stats=byDateRange` con `group=sabermetrics`, responde 200 pero con 0 splits (vacía; comprobado a mano). `stats=season&group=sabermetrics` también devuelve vacío. `stats=byDateRange&group=hitting` sí respeta las fechas (Judge: 58 juegos y 21 HR al 2025-06-01; 152 juegos y 53 HR al 2025-09-28; cifras comprobadas a mano, no las imprime el script) pero sus stats no traen el campo `war`. Conclusión: las estadísticas normales se pueden cortar por fecha, el WAR no.

### standingsByDate: yes

`standings?leagueId=103,104&season=2025&date=2025-06-01` devuelve 30 equipos con 57 a 61 juegos jugados, y el resultado cambia con la fecha (`date=2025-09-28` da otra tabla). Sirve para reconstruir récord y posición de cualquier día.

### seasonsEndpoint: yes

`seasons/2026?sportId=1` devuelve `regularSeasonStartDate=2026-03-25` y `regularSeasonEndDate=2026-09-27`.

## Consecuencias para el plan

- Task 3b (backtest con WAR a mitad de temporada) se omite: no hay WAR por fecha en la API.
- Los porcentajes de probabilidad de temporada calculados a mitad de año quedan con la etiqueta de "sin validar", porque no se pueden contrastar con un WAR cortado a esa fecha.
- Lo que sí está disponible por fecha para Task 13: standings (`date=`), stats normales con `stats=byDateRange` y las fechas de la temporada.

## Formato de WAR en las tablas de BBRef (comprobado contra `data/raw`)

Se contaron las celdas `<td data-stat="WAR">` y `<td data-stat="WAR_pitch">` con un regex que acepta etiquetas internas. Resultado exacto:

- `bbref_awards_2016.html` a `bbref_awards_2025.html` (10 archivos): 0 celdas vacías en `WAR` y en `WAR_pitch`. En cada archivo, 2 celdas de `WAR` y 4 de `WAR_pitch` vienen envueltas (los ganadores): 30 como `<strong><em>N</em></strong>` y 30 como `<strong>N</strong>`. Ejemplo 2025: 99 celdas `WAR` (2 envueltas, 2 negativas) y 38 `WAR_pitch` (4 envueltas). Texto interno siempre `-?\d+\.\d`.
- `bbref_2026_value_pitching.html` (`WAR_pitch`): 31 celdas, 0 vacías, 0 envueltas, todas con un decimal.
- `bbref_2026_value_batting_md.json` (markdown de Firecrawl, no HTML): tabla de equipos con 32 filas (una es el encabezado repetido) y tabla de jugadores con 906 filas; 0 celdas vacías en ambas. En la de jugadores hay celdas envueltas en markdown (`**7.1**`, `**_9.8_**`).
- `bbref_2026_advanced_batting.html`: no tiene columna `WAR` (0 celdas).

Error de la primera versión de esta nota: se había contado "2 de 99" y "4 de 38" celdas vacías con un regex `[^<]*` que no ve el texto dentro de `<strong>`, y esas eran las celdas de los ganadores, no celdas vacías.

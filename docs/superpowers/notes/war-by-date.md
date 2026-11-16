# WAR por fecha en la MLB Stats API (sonda del 2026-11-16)

Sonda: `python scripts/probe_war_by_date.py` (urllib, sin llave). Jugador de control: Aaron Judge (592450, bateo) y Tarik Skubal (669373, pitcheo), temporada 2025, rango `startDate=2025-03-01` contra `endDate=2025-06-01` y `endDate=2025-09-28`.

## Los cuatro hechos

- `sabermetricsDateRange: no`
- `standingsByDate: yes`
- `seasonsEndpoint: yes`
- Formato de la columna `WAR` en BBRef: texto con un decimal (`7.2`, `-0.3`), celda vacía `''` cuando no hay dato (por ejemplo 2 de 99 filas en la tabla de votación MVP 2025 y 4 de 38 en la de Cy Young), sin signo `+`.

## Detalle

### sabermetricsDateRange: no

`stats=sabermetrics` acepta `startDate` y `endDate` (responde 200) pero los ignora. Devuelve el WAR de toda la temporada con cualquier fecha:

| Forma | Fecha de corte | WAR Judge | Jugadores devueltos |
|---|---|---|---|
| `stats=sabermetrics&group=hitting` | 2025-06-01 | 10.04269 | 765 |
| `stats=sabermetrics&group=hitting` | 2025-09-28 | 10.04269 | 765 |
| `stats=sabermetrics&group=pitching` (Skubal) | 2025-06-01 | 6.70775 | n/d |
| `stats=sabermetrics&group=pitching` (Skubal) | 2025-09-28 | 6.70775 | n/d |

Valor idéntico en las dos fechas, así que no cumple la prueba estricta (0 < corto < largo).

La otra forma pedida, `stats=byDateRange` con `group=sabermetrics`, responde 200 pero con 0 splits (vacía). `stats=season&group=sabermetrics` también devuelve vacío. `stats=byDateRange&group=hitting` sí respeta las fechas (Judge: 58 juegos y 21 HR al 2025-06-01; 152 juegos y 53 HR al 2025-09-28) pero sus stats no traen el campo `war`. Conclusión: las estadísticas normales se pueden cortar por fecha, el WAR no.

### standingsByDate: yes

`standings?leagueId=103,104&season=2025&date=2025-06-01` devuelve 30 equipos con 57 a 61 juegos jugados, y el resultado cambia con la fecha (`date=2025-09-28` da otra tabla). Sirve para reconstruir récord y posición de cualquier día.

### seasonsEndpoint: yes

`seasons/2026?sportId=1` devuelve `regularSeasonStartDate=2026-03-25` y `regularSeasonEndDate=2026-09-27`.

## Consecuencias para el plan

- Task 3b (backtest con WAR a mitad de temporada) se omite: no hay WAR por fecha en la API.
- Los porcentajes de probabilidad de temporada calculados a mitad de año quedan con la etiqueta de "sin validar", porque no se pueden contrastar con un WAR cortado a esa fecha.
- Lo que sí está disponible por fecha para Task 13: standings (`date=`), stats normales con `stats=byDateRange` y las fechas de la temporada.

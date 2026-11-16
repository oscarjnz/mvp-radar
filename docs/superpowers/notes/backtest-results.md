# Resultados de la prueba contra el pasado (2026-11-16)

Generado con `python scripts/radar/backtest.py` (código en `scripts/radar/backtest.py`, salida en `web/public/data/model_report.json`). Validación dejando un año afuera: para cada año de 2016 a 2025 se ajusta el modelo con los otros nueve años (ambas ligas) y se predicen las dos ligas del año dejado afuera. 20 votaciones por premio. Probabilidad de ganar por simulación (20000 corridas, semilla 7), sin el tope a lanzadores de `cap_pitchers`: se mide el modelo crudo. El modelo, las variables y los umbrales no se ajustaron para pasar la puerta.

Puerta de publicación (tres condiciones, todas necesarias): (1) aciertos del líder del modelo mayores o iguales a los del líder de WAR; (2) Brier menor que el del modelo base solo con WAR; (3) calibración dentro de 0.15 en los grupos con al menos 3 votados (n cuenta votados cuya probabilidad cae en el grupo; los de menos de 0.10 no entran a ningún grupo; si ningún grupo llega a 3, la condición no pasa).

## MVP: la puerta NO pasa (publishPercent = false)

| Métrica | Modelo | Referencia |
|---|---|---|
| Votaciones | 20 | |
| Aciertos del líder | 13 | líder de WAR: 12 (rango esperado 10 a 14) |
| Puesto medio del ganador | 1.75 | |
| Brier | 0.4357 | modelo solo WAR: 0.6059 |
| sigma del ajuste completo | 0.1547 | |

Condiciones: aciertos PASA (13 >= 12), Brier PASA (0.4357 < 0.6059), calibración FALLA.

| Grupo de probabilidad | n | Predicho | Observado | Diferencia |
|---|---|---|---|---|
| [0.10, 0.30) | 26 | 0.168 | 0.192 | 0.024 |
| [0.30, 0.50) | 8 | 0.373 | 0.375 | 0.002 |
| [0.50, 1.00] | 12 | 0.722 | 0.917 | 0.195 |

Falla porque en el grupo más alto el modelo dijo 72 % en promedio y los favoritos ganaron el 92 % de las veces (11 de 12): la diferencia de 0.195 supera la tolerancia de 0.15 por 0.045. El modelo es subconfiado con sus favoritos claros (sigma de 0.155 sobre un share que va de 0 a 1 reparte demasiada probabilidad entre los perseguidores). Los grupos bajos están bien calibrados. Consecuencia: el tablero del MVP cae al respaldo por orden, sin porcentajes (Task 7).

Coeficientes del ajuste con todos los años: constante -0.0187, WAR 0.1687 por desviación estándar, playoffs 0.0898, jonrones 0.0634 por cada 10, lanzador -0.0220.

Sobre lanzadores con probabilidad alta sin respaldo histórico: en la prueba, los únicos lanzadores del MVP con más de 10 % fueron Shane Bieber 2020 AL (28 %, perdió) y Hyun Jin Ryu 2020 AL (10.8 %, perdió), ambos de la temporada de 60 juegos. El tope de 15 % de Task 2 se queda como regla de presentación.

## Cy Young: la puerta PASA (publishPercent = true)

| Métrica | Modelo | Referencia |
|---|---|---|
| Votaciones | 20 | |
| Aciertos del líder | 15 | líder de WAR: 13 (rango esperado 11 a 15) |
| Puesto medio del ganador | 1.50 | |
| Brier | 0.4456 | modelo solo WAR: 0.5442 |
| sigma del ajuste completo | 0.1890 | |

Condiciones: aciertos PASA (15 >= 13), Brier PASA (0.4456 < 0.5442), calibración PASA.

| Grupo de probabilidad | n | Predicho | Observado | Diferencia |
|---|---|---|---|---|
| [0.10, 0.30) | 22 | 0.174 | 0.091 | 0.083 |
| [0.30, 0.50) | 15 | 0.394 | 0.533 | 0.139 |
| [0.50, 1.00] | 10 | 0.749 | 0.800 | 0.051 |

Pasa con poco margen en el grupo medio (0.139 contra 0.15). Con solo 20 votaciones y 10 a 15 votados por grupo, el margen es estadísticamente frágil: conviene repetir la prueba cuando entre 2026 a los datos históricos. Coeficientes del ajuste completo: constante -0.0486, WAR 0.1678 por desviación estándar, efectividad 0.0975 por desviación estándar (mejor es positivo), victorias 0.1022 por cada 5, playoffs 0.0161.

## Notas

- `midseasonValidated` queda en false para ambos premios: la prueba usa votaciones de fin de temporada, no valida el modelo a mitad de año.
- Brier por votación suma (p - y)^2 sobre todos los votados y se promedia entre votaciones; un modelo que reparte probabilidad uniforme entre 22 votados da cerca de 0.95, uno perfecto da 0.
- El informe es determinista salvo `generatedAt`; `main()` conserva la hora anterior si el contenido no cambió.

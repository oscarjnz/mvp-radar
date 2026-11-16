"""Filas y matriz de diseno del modelo de cuota de votos (MVP y Cy Young).

Reexpresa la regresion de build_history.py y build_history_cy.py: cuota de voto ~ WAR_z + resto de variables,
con WAR_z (y efectividad_z en el Cy Young) calculados por (anio, liga) dentro del grupo de referencia.
"""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np

# columnas de la matriz de diseno por premio
FEATURES = {
    "mvp": ["const", "war_z", "playoffs", "hr10", "pitcher"],
    "cy": ["const", "war_z", "era_z", "wins5", "playoffs"],
}

# Tamano tipico del grupo de votados por boleta (mediana real de data/history_rows_*.json, 2016 a 2025:
# MVP 22.5 candidatos por (anio, liga), redondeado a 22; Cy Young 10). En vivo, z_ref es el grupo de los
# Z_POOL[premio] candidatos con mas WAR de la liga, equivalente al grupo de votados.
Z_POOL = {"mvp": 22, "cy": 10}


@dataclass
class Row:
    year: int
    lg: str
    war: float
    playoffs: float
    hr: float
    role: str  # 'hitter' | 'pitcher' | 'twoway'
    era: Optional[float]
    wins: Optional[float]
    share: Optional[float]
    id: Optional[int]
    name: str


def load_history_rows(award: str, data_dir: Path) -> list:
    """Votados de 2016 a 2025 (poblacion de la regresion de history*.json). share va de 0 a 1."""
    path = Path(data_dir) / f"history_rows_{award}.json"
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    return [
        Row(year=int(r["year"]), lg=r["lg"], war=float(r["war"]), playoffs=float(r["playoffs"]), hr=float(r["hr"] or 0.0),
            role=r["role"], era=None if r["era"] is None else float(r["era"]),
            wins=None if r["wins"] is None else float(r["wins"]),
            share=None if r["share"] is None else float(r["share"]), id=r.get("id"), name=r["name"])
        for r in raw
    ]


def _stats(group: list, attr: str) -> tuple:
    vals = [getattr(r, attr) for r in group if getattr(r, attr) is not None]
    if not vals:
        return 0.0, 1.0
    return float(np.mean(vals)), float(np.std(vals)) or 1.0


def design_matrix(rows: list, award: str, z_ref: Optional[list] = None) -> np.ndarray:
    """Matriz (n x k) con las columnas de FEATURES[award].

    war_z y era_z usan media y desviacion del grupo z_ref de la misma (anio, liga); sin z_ref, el propio rows.
    era_z es positivo cuando la efectividad es mejor (menor ERA). Si z_ref no trae filas de esa (anio, liga),
    se usa todo z_ref.
    """
    if award not in FEATURES:
        raise ValueError(f"premio desconocido: {award}")
    ref = rows if z_ref is None else z_ref
    groups = {}
    for r in ref:
        groups.setdefault((r.year, r.lg), []).append(r)
    cache = {}
    out = []
    for r in rows:
        key = (r.year, r.lg)
        if key not in cache:
            group = groups.get(key) or ref
            cache[key] = (_stats(group, "war"), _stats(group, "era"))
        (wm, ws), (em, es) = cache[key]
        war_z = (r.war - wm) / ws
        if award == "mvp":
            out.append([1.0, war_z, r.playoffs, r.hr / 10.0, 1.0 if r.role == "pitcher" else 0.0])
        else:
            if r.era is None or r.wins is None:
                raise ValueError(f"el Cy Young requiere era y wins: {r.name} {r.year}")
            out.append([1.0, war_z, (em - r.era) / es, r.wins / 5.0, r.playoffs])
    return np.array(out, dtype=float)

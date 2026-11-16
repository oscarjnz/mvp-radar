"""Prueba contra el pasado (dejando un anio afuera) y puerta de publicacion de porcentajes.

Una votacion es un (anio, liga). El ganador real es el votado con mayor share (empates: el primero del archivo).
Para cada anio se ajusta el modelo con los demas anios (ambas ligas) y se predicen las dos ligas del anio dejado
afuera. La probabilidad de ganar sale de win_probabilities (n_sims=20000, seed=7), sin el tope a lanzadores de
cap_pitchers: la prueba mide el modelo crudo, no la regla de presentacion.

Se ejecuta como script: python scripts/radar/backtest.py
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np

if __package__ in (None, ""):  # ejecucion directa como script
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from radar.features import FEATURES, design_matrix, load_history_rows
    from radar.model import fit, win_probabilities
else:
    from .features import FEATURES, design_matrix, load_history_rows
    from .model import fit, win_probabilities

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "data"
REPORT_PATH = ROOT / "web" / "public" / "data" / "model_report.json"

N_SIMS = 20000
SEED = 7
# grupos de calibracion: [lo, hi) y el ultimo cerrado en 1.0
BINS = [(0.10, 0.30), (0.30, 0.50), (0.50, 1.0)]
CAL_TOLERANCE = 0.15
CAL_MIN_N = 3

LABELS = {
    "const": "Constante",
    "war_z": "WAR (en desviaciones estandar de la boleta)",
    "playoffs": "Equipo en playoffs",
    "hr10": "Jonrones (por cada 10)",
    "pitcher": "Lanzador",
    "era_z": "Efectividad (en desviaciones estandar, mejor es positivo)",
    "wins5": "Victorias (por cada 5)",
}


def _fit_columns(rows: list, award: str, columns: list) -> tuple:
    """Minimos cuadrados de share sobre las columnas elegidas por nombre. Devuelve (beta, sigma)."""
    idx = [FEATURES[award].index(c) for c in columns]
    X = design_matrix(rows, award)[:, idx]
    y = np.array([r.share for r in rows], dtype=float)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta, float(np.std(y - X @ beta))


def _contests(rows: list) -> dict:
    out = {}
    for r in rows:
        out.setdefault((r.year, r.lg), []).append(r)
    return out


def leave_one_year_out(award: str, rows: list, features_subset: Optional[list] = None) -> dict:
    """Validacion dejando un anio afuera.

    Metricas: contests (votaciones), modelHits (el primero del modelo es el ganador real), warLeaderHits (el votado
    con mas WAR es el ganador real), meanWinnerRank (puesto medio del ganador real en el orden del modelo, 1 es
    el primero), brier (suma de (p - y)^2 sobre todos los votados, promediada entre votaciones) y calibration.

    calibration: lista de grupos {lo, hi, n, predicted, observed}. Se juntan todos los votados de todas las
    votaciones; cada votado cae en el grupo donde esta su probabilidad p (los de p < 0.10 quedan fuera).
    n es el numero de votados (entradas candidato por votacion) en el grupo, predicted es la media de p y
    observed la fraccion de esos votados que ganaron de verdad.
    """
    columns = list(features_subset) if features_subset is not None else list(FEATURES[award])
    all_contests = _contests(rows)
    years = sorted({r.year for r in rows})
    model_hits = war_hits = 0
    ranks = []
    briers = []
    entries = []  # (p, y) de cada votado
    for year in years:
        train = [r for r in rows if r.year != year]
        beta, sigma = _fit_columns(train, award, columns)
        idx = [FEATURES[award].index(c) for c in columns]
        for (y_, lg), group in sorted(all_contests.items()):
            if y_ != year:
                continue
            pred = design_matrix(group, award)[:, idx] @ beta
            shares = np.array([r.share for r in group], dtype=float)
            winner = int(np.argmax(shares))
            leader = int(np.argmax(pred))
            war_leader = int(np.argmax([r.war for r in group]))
            model_hits += leader == winner
            war_hits += war_leader == winner
            order = np.argsort(-pred, kind="stable")
            ranks.append(int(np.where(order == winner)[0][0]) + 1)
            probs = win_probabilities(pred, sigma, n_sims=N_SIMS, seed=SEED)
            won = np.zeros(len(group))
            won[winner] = 1.0
            briers.append(float(np.sum((probs - won) ** 2)))
            entries.extend(zip(probs.tolist(), won.tolist()))
    calibration = []
    for i, (lo, hi) in enumerate(BINS):
        last = i == len(BINS) - 1
        inside = [(p, y) for p, y in entries if lo <= p < hi or (last and p == hi)]
        if inside:
            calibration.append({"lo": lo, "hi": hi, "n": len(inside),
                                "predicted": round(float(np.mean([p for p, _ in inside])), 4),
                                "observed": round(float(np.mean([y for _, y in inside])), 4)})
        else:
            calibration.append({"lo": lo, "hi": hi, "n": 0, "predicted": None, "observed": None})
    return {
        "contests": len(ranks),
        "modelHits": int(model_hits),
        "warLeaderHits": int(war_hits),
        "meanWinnerRank": round(float(np.mean(ranks)), 3),
        "brier": round(float(np.mean(briers)), 5),
        "calibration": calibration,
    }


def baseline_war_only(award: str, rows: list) -> dict:
    """Mismo formato que leave_one_year_out, con un modelo que solo usa const y war_z."""
    return leave_one_year_out(award, rows, features_subset=["const", "war_z"])


def evaluate_gate(model_metrics: dict, baseline: dict) -> dict:
    """Aplica las tres condiciones para publicar porcentajes.

    hits: aciertos del lider del modelo mayores o iguales a los del lider de WAR.
    brier: Brier del modelo menor que el del modelo base solo con WAR.
    calibration: |predicted - observed| <= 0.15 en todos los grupos con n >= 3 (n es el numero de votados cuya
    probabilidad cae en el grupo). Si ningun grupo llega a n = 3 no hay evidencia de calibracion y no pasa.
    """
    hits = model_metrics["modelHits"] >= model_metrics["warLeaderHits"]
    brier = model_metrics["brier"] < baseline["brier"]
    counted = [g for g in model_metrics["calibration"] if g["n"] >= CAL_MIN_N]
    calibration = bool(counted) and all(abs(g["predicted"] - g["observed"]) <= CAL_TOLERANCE for g in counted)
    return {"hits": bool(hits), "brier": bool(brier), "calibration": bool(calibration),
            "passed": bool(hits and brier and calibration)}


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_report(data_dir: Path) -> dict:
    """Informe por premio. Es determinista salvo generatedAt (hora UTC de la corrida)."""
    report = {}
    for award in ("mvp", "cy"):
        rows = load_history_rows(award, data_dir)
        metrics = leave_one_year_out(award, rows)
        base = baseline_war_only(award, rows)
        gate = evaluate_gate(metrics, base)
        beta, sigma = _fit_columns(rows, award, list(FEATURES[award]))
        report[award] = {
            "contests": metrics["contests"],
            "modelHits": metrics["modelHits"],
            "warLeaderHits": metrics["warLeaderHits"],
            "meanWinnerRank": metrics["meanWinnerRank"],
            "brier": metrics["brier"],
            "baselineBrier": base["brier"],
            "calibration": metrics["calibration"],
            "gate": gate,
            "publishPercent": gate["passed"],
            "midseasonValidated": False,
            "sigma": round(sigma, 5),
            "coefs": [{"label": LABELS[name], "value": round(float(b), 5)}
                      for name, b in zip(FEATURES[award], beta)],
            "generatedAt": _now_iso(),
        }
    return report


def _strip(report: dict) -> dict:
    return {k: {kk: vv for kk, vv in v.items() if kk != "generatedAt"} for k, v in report.items()}


def main() -> None:
    report = build_report(DEFAULT_DATA)
    if REPORT_PATH.exists():
        with open(REPORT_PATH, encoding="utf-8") as fh:
            previous = json.load(fh)
        # si el contenido no cambio, se conserva la hora anterior para que el archivo versionado no genere diff
        for award, section in report.items():
            prev = previous.get(award)
            if prev and _strip({award: prev}) == _strip({award: section}):
                section["generatedAt"] = prev["generatedAt"]
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    for award, r in report.items():
        print(f"{award}: contests={r['contests']} modelHits={r['modelHits']} warLeaderHits={r['warLeaderHits']} "
              f"rank={r['meanWinnerRank']} brier={r['brier']} base={r['baselineBrier']} gate={r['gate']}")
        for g in r["calibration"]:
            print(f"   [{g['lo']},{g['hi']}) n={g['n']} predicted={g['predicted']} observed={g['observed']}")


if __name__ == "__main__":
    main()

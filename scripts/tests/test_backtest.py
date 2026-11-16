"""Pruebas de la validacion dejando un anio afuera y de la puerta de publicacion."""
from pathlib import Path

from radar.backtest import build_report, evaluate_gate, leave_one_year_out
from radar.features import load_history_rows

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


def _metrics(model_hits=12, war_hits=12, brier=0.02, calibration=None):
    return {"modelHits": model_hits, "warLeaderHits": war_hits, "brier": brier,
            "calibration": calibration if calibration is not None else []}


def _group(predicted, observed, n=8, lo=0.30, hi=0.50):
    return {"lo": lo, "hi": hi, "n": n, "predicted": predicted, "observed": observed}


def test_contest_count():
    rows = load_history_rows("mvp", DATA)
    assert leave_one_year_out("mvp", rows)["contests"] == 20


def test_war_leader_hits_matches_history():
    mvp = leave_one_year_out("mvp", load_history_rows("mvp", DATA))
    cy = leave_one_year_out("cy", load_history_rows("cy", DATA))
    assert 10 <= mvp["warLeaderHits"] <= 14
    assert 11 <= cy["warLeaderHits"] <= 15


def test_gate_requires_all_three():
    ok_cal = [_group(0.40, 0.45)]
    # aciertos menores que el lider de WAR: no pasa aunque Brier y calibracion pasen
    gate = evaluate_gate(_metrics(model_hits=11, war_hits=12, brier=0.02, calibration=ok_cal), {"brier": 0.03})
    assert gate == {"hits": False, "brier": True, "calibration": True, "passed": False}
    # las tres condiciones cumplidas
    gate = evaluate_gate(_metrics(model_hits=12, war_hits=12, brier=0.02, calibration=ok_cal), {"brier": 0.03})
    assert gate["passed"] is True
    # Brier peor que el del modelo base
    gate = evaluate_gate(_metrics(brier=0.04, calibration=ok_cal), {"brier": 0.03})
    assert gate["brier"] is False and gate["passed"] is False
    # calibracion fuera de 0.15 en un grupo con n >= 3
    gate = evaluate_gate(_metrics(calibration=[_group(0.40, 0.80)]), {"brier": 0.03})
    assert gate["calibration"] is False and gate["passed"] is False


def test_gate_ignores_groups_with_n_below_3():
    # el grupo malo tiene n = 2, no cuenta
    bad_but_small = [_group(0.40, 0.45), _group(0.20, 0.90, n=2, lo=0.10, hi=0.30)]
    gate = evaluate_gate(_metrics(calibration=bad_but_small), {"brier": 0.03})
    assert gate["calibration"] is True
    # con n = 3 ya cuenta
    bad_counted = [_group(0.40, 0.45), _group(0.20, 0.90, n=3, lo=0.10, hi=0.30)]
    gate = evaluate_gate(_metrics(calibration=bad_counted), {"brier": 0.03})
    assert gate["calibration"] is False


def test_report_shape():
    report = build_report(DATA)
    for award in ("mvp", "cy"):
        r = report[award]
        assert isinstance(r["publishPercent"], bool)
        assert r["midseasonValidated"] is False
        assert r["contests"] == 20
        assert set(r["gate"]) == {"hits", "brier", "calibration", "passed"}
        assert r["publishPercent"] == r["gate"]["passed"]
        assert all({"label", "value"} <= set(c) for c in r["coefs"])

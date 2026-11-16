"""Pruebas del modelo de cuota de votos y de la simulacion de probabilidad de ganar."""
import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from radar.features import FEATURES, design_matrix, load_history_rows
from radar.model import cap_pitchers, fit, predict_share, win_probabilities

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


def _regression_n(name):
    with open(ROOT / "web" / "public" / "data" / name, encoding="utf-8") as fh:
        return json.load(fh)["summary"]["regression"]["n"]


def test_history_rows_count():
    assert len(load_history_rows("mvp", DATA)) == _regression_n("history.json")
    assert len(load_history_rows("cy", DATA)) == _regression_n("history_cy.json")


def test_fit_reproduces_known_coefficients():
    rows = load_history_rows("mvp", DATA)
    model = fit(rows, "mvp")
    beta = dict(zip(model.features, model.beta))
    assert 0.14 <= beta["war_z"] <= 0.20
    X = design_matrix(rows, "mvp")
    y = np.array([r.share for r in rows])
    pred = X @ model.beta
    r2 = 1 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2)
    assert r2 > 0.55
    assert model.features == FEATURES["mvp"]
    assert model.sigma > 0


def test_probabilities_sum_to_one_and_order():
    p = win_probabilities(np.array([0.5, 0.3, 0.1]), 0.05)
    assert abs(p.sum() - 1.0) < 1e-9
    assert list(np.argsort(-p)) == [0, 1, 2]


def test_probabilities_deterministic():
    a = win_probabilities(np.array([0.5, 0.3, 0.1]), 0.05)
    b = win_probabilities(np.array([0.5, 0.3, 0.1]), 0.05)
    assert np.array_equal(a, b)


def test_cap_pitchers():
    out, capped = cap_pitchers(np.array([0.4, 0.5, 0.1]), ["hitter", "pitcher", "hitter"], cap=0.15)
    assert abs(out[1] - 0.15) < 1e-12
    assert abs(out.sum() - 1.0) < 1e-12
    assert capped == [False, True, False]


def test_z_ref_changes_scores():
    rows = load_history_rows("mvp", DATA)
    base = [r for r in rows if r.year == 2024 and r.lg == "AL"]
    ref_low = [replace(r, war=r.war - 2.0) for r in base]
    a = design_matrix(base[:1], "mvp", z_ref=base)
    b = design_matrix(base[:1], "mvp", z_ref=ref_low)
    col = FEATURES["mvp"].index("war_z")
    assert a[0, col] != b[0, col]


def test_predict_share_shape():
    rows = load_history_rows("cy", DATA)
    model = fit(rows, "cy")
    assert predict_share(model, rows[:5]).shape == (5,)

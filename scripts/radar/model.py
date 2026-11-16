"""Modelo lineal de cuota de votos y probabilidad de ganar por simulacion."""
from dataclasses import dataclass
from typing import Optional

import numpy as np

from .features import FEATURES, design_matrix


@dataclass
class Model:
    award: str
    beta: np.ndarray
    sigma: float
    features: list


def fit(rows: list, award: str) -> Model:
    """Minimos cuadrados de share sobre la matriz de diseno; sigma es la desviacion de los residuos."""
    X = design_matrix(rows, award)
    y = np.array([r.share for r in rows], dtype=float)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    sigma = float(np.std(y - X @ beta))
    return Model(award=award, beta=beta, sigma=sigma, features=list(FEATURES[award]))


def predict_share(model: Model, rows: list, z_ref: Optional[list] = None) -> np.ndarray:
    return design_matrix(rows, model.award, z_ref) @ model.beta


def win_probabilities(shares: np.ndarray, sigma: float, n_sims: int = 20000, seed: int = 7) -> np.ndarray:
    """Probabilidad de quedar primero: ruido normal independiente por candidato y conteo de primeros lugares."""
    shares = np.asarray(shares, dtype=float)
    rng = np.random.default_rng(seed)
    noisy = shares[None, :] + sigma * rng.standard_normal((n_sims, shares.size))
    wins = np.bincount(np.argmax(noisy, axis=1), minlength=shares.size)
    return wins / float(n_sims)


def cap_pitchers(probs: np.ndarray, roles: list, cap: float = 0.15) -> tuple:
    """Recorta a los lanzadores sobre el tope y reparte el exceso proporcionalmente entre los demas.

    Devuelve (probabilidades, marcas de recortados). Repite hasta que ningun lanzador exceda el tope.
    """
    p = np.array(probs, dtype=float)
    is_pit = np.array([r == "pitcher" for r in roles])
    capped = np.zeros(p.size, dtype=bool)
    for _ in range(p.size + 1):
        over = is_pit & (p > cap + 1e-12)
        if not over.any():
            break
        excess = float((p[over] - cap).sum())
        p[over] = cap
        capped |= over
        free = ~capped
        base = p[free].sum()
        if base <= 0:
            break
        p[free] += excess * p[free] / base
    return p, [bool(c) for c in capped]

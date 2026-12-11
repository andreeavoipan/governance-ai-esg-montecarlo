"""Structural model of 'Governance Strength and AI Adoption' (MDPI World, world-4742010).

Single reference implementation. Every table and figure of the manuscript is
generated from the functions in this module by ``run_all.py``.

Model (inputs A, G in [0, 1]; outputs on a 0-100 scale)
--------------------------------------------------------
INNOV = clip100( (b1*A + b2*G_I + b3*A*G) * 100 - kI*G*100 + e_I ),       e_I ~ N(0, sI^2)
R01   = clip01( max(a1*A - a2*G, rho) + e_R ),                              e_R ~ N(0, sR^2)  (0-1 scale)
RISK  = 100 * R01
ESG   = clip100( (bgov*G + bai*A) * 100 - gamma*R01 + e_E ),               e_E ~ N(0, sE^2)
PERF  = clip100( wI*INNOV + wE*ESG - wR*RISK - kP*G*100 + e_P ),           e_P ~ N(0, sP^2)

with G_I = (1 - lam)*G + lam*4*G*(1 - G) (inverted-U option; lam = 0 in the baseline)
and kI = kP = 0 in the baseline. Noise is added after the deterministic part has been
put on its reporting scale (0-100 for INNOV, ESG, PERF; 0-1 for R01), then the result is
truncated to its admissible range. Baseline noise: sI = sE = sP = 2 (0-100 scale),
sR = 0.02 (0-1 scale, i.e. 2 points on the reported 0-100 risk scale).
"""
from dataclasses import dataclass, replace, field
import numpy as np
from scipy.stats import norm

# --------------------------------------------------------------------------- parameters
@dataclass(frozen=True)
class Params:
    b1: float = 0.70      # AI -> innovation (direct)
    b2: float = 0.15      # governance -> innovation (direct)
    b3: float = 0.15      # AI x governance interaction
    a1: float = 0.60      # AI -> risk (gross)
    a2: float = 0.50      # governance -> risk (mitigation)
    rho: float = 0.05     # irreducible risk floor (0-1 scale)
    bgov: float = 0.85    # governance -> ESG
    bai: float = 0.10     # AI -> ESG (direct)
    gamma: float = 20.0   # risk -> ESG penalty (points at R01 = 1)
    wI: float = 0.50      # firm-performance weights (sum to 1)
    wE: float = 0.30
    wR: float = 0.20

BASE = Params()

# triangular [min, mode, max] ranges of Table 2 (second-order Monte Carlo)
LIT = dict(b1=(0.50, 0.70, 0.90), b2=(0.05, 0.15, 0.25), b3=(0.05, 0.15, 0.25),
           a1=(0.40, 0.60, 0.80), a2=(0.30, 0.50, 0.70), rho=(0.02, 0.05, 0.08),
           bgov=(0.70, 0.85, 0.95), bai=(0.05, 0.10, 0.20), gamma=(10.0, 20.0, 30.0))
W_I, W_E, W_R = (0.40, 0.50, 0.60), (0.20, 0.30, 0.40), (0.10, 0.30)

@dataclass(frozen=True)
class Options:
    sig: tuple = (2.0, 2.0, 2.0, 0.02)   # sI, sE, sP (0-100 scale), sR (0-1 scale)
    lam: float = 0.0                     # inverted-U intensity on the direct governance->innovation path
    kI: float = 0.0                      # governance cost on innovation
    kP: float = 0.0                      # governance cost on firm performance
    rho_AG: float = 0.0                  # within-scenario A-G correlation (Gaussian copula)
    widen: float = 0.0                   # scenario-box widening factor w

BASE_OPT = Options()

# --------------------------------------------------------------------------- scenarios
SCEN = ['S1', 'S2', 'S3', 'S4']
SCEN_LONG = ['S1 Innovation-driven', 'S2 Compliance-driven', 'S3 Balanced', 'S4 Hybrid AI-ESG']
AIR = np.array([[0.70, 0.90], [0.20, 0.40], [0.45, 0.65], [0.70, 0.90]])
GOVR = np.array([[0.20, 0.40], [0.70, 0.90], [0.45, 0.65], [0.70, 0.90]])

def boxes(widen=0.0):
    """Scenario boxes, optionally widened about their centres by factor (1 + widen) and clipped to [0, 1]."""
    if widen == 0:
        return AIR.copy(), GOVR.copy()
    A2, G2 = AIR.copy(), GOVR.copy()
    for k in range(4):
        for B, src in ((A2, AIR), (G2, GOVR)):
            c, h = src[k].mean(), np.diff(src[k])[0] / 2 * (1 + widen)
            B[k] = [max(0.0, c - h), min(1.0, c + h)]
    return A2, G2

# --------------------------------------------------------------------------- sampling helpers
def tri(rng, v):
    return rng.triangular(v[0], v[1], v[2])

def draw_weights(rng, rI=W_I, rE=W_E, rR=W_R):
    """wI ~ Tri(rI), wE ~ Tri(rE), accepted only if wR = 1 - wI - wE lies in rR (rejection sampling).
    The weights always sum to exactly 1 and respect every range in Table 2."""
    for _ in range(10000):
        wI, wE = tri(rng, rI), tri(rng, rE)
        wR = 1.0 - wI - wE
        if rR[0] <= wR <= rR[1]:
            return wI, wE, wR
    raise RuntimeError('no admissible weight triple')

def draw_params(rng, lit=LIT, base=BASE):
    p = {k: tri(rng, v) for k, v in lit.items()}
    wI, wE, wR = draw_weights(rng)
    return replace(base, **p, wI=wI, wE=wE, wR=wR)

def draw_AG(rng, k, n, opt=BASE_OPT):
    A_box, G_box = boxes(opt.widen)
    if opt.rho_AG == 0:
        u = rng.random((n, 2))
    else:
        z = rng.multivariate_normal([0, 0], [[1, opt.rho_AG], [opt.rho_AG, 1]], n)
        u = norm.cdf(z)
    A = A_box[k, 0] + np.diff(A_box[k])[0] * u[:, 0]
    G = G_box[k, 0] + np.diff(G_box[k])[0] * u[:, 1]
    return A, G

# --------------------------------------------------------------------------- the model
def outcomes(A, G, p=BASE, opt=BASE_OPT, rng=None):
    """Model outputs for input arrays A, G. With rng=None the deterministic (noise-free) outputs are returned."""
    sI, sE, sP, sR = opt.sig
    n = np.shape(A)
    e = (lambda s: 0.0) if rng is None else (lambda s: s * rng.standard_normal(n))
    GI = (1 - opt.lam) * G + opt.lam * 4 * G * (1 - G)
    INNOV = np.clip((p.b1 * A + p.b2 * GI + p.b3 * A * G) * 100 - opt.kI * G * 100 + e(sI), 0, 100)
    R01 = np.clip(np.maximum(p.a1 * A - p.a2 * G, p.rho) + e(sR), 0, 1)
    RISK = 100 * R01
    ESG = np.clip((p.bgov * G + p.bai * A) * 100 - p.gamma * R01 + e(sE), 0, 100)
    PERF = np.clip(p.wI * INNOV + p.wE * ESG - p.wR * RISK - opt.kP * G * 100 + e(sP), 0, 100)
    return dict(INNOV=INNOV, RISK=RISK, ESG=ESG, PERF=PERF)

def simulate(k, n, seed, p=BASE, opt=BASE_OPT):
    """Simulate scenario k (0-based) with n draws from a fixed seed."""
    rng = np.random.default_rng(seed)
    A, G = draw_AG(rng, k, n, opt)
    out = outcomes(A, G, p, opt, rng)
    out.update(AI=A, GOV=G)
    return out

def scenario_means(p, opt, n, seed_of_k):
    return np.array([simulate(k, n, seed_of_k(k), p, opt)['PERF'].mean() for k in range(4)])

# --------------------------------------------------------------------------- statistics
def cohen_d(x, y):
    return (x.mean() - y.mean()) / np.sqrt((x.var(ddof=1) + y.var(ddof=1)) / 2)

def prob_superiority(x, y):
    """P(X > Y) + 0.5 P(X = Y) over all pairs (exact, via sorting) = Mann-Whitney U / (n_x n_y)."""
    ys = np.sort(y)
    less = np.searchsorted(ys, x, side='left')
    leq = np.searchsorted(ys, x, side='right')
    return (less.sum() + 0.5 * (leq - less).sum()) / (len(x) * len(y))

"""run_all.py - regenerates every table and figure of the manuscript from govmc/model.py.

Usage:  python run_all.py            (about 5-10 minutes on a laptop)
Outputs: results/tables/*.csv, results/figures/*.png|pdf, results/summary.json, results/run_log.txt
All random numbers come from numpy.random.default_rng with the fixed seeds listed in README.md.
"""
import itertools, json, sys, time, platform
from dataclasses import replace, asdict
from pathlib import Path
import numpy as np
import pandas as pd
import scipy
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.stats import kruskal

from govmc.model import (BASE, BASE_OPT, LIT, SCEN, SCEN_LONG, AIR, GOVR, Options,
                         simulate, outcomes, draw_params, tri, cohen_d, prob_superiority,
                         Params, W_I, W_E, W_R)

OUT = Path('results'); TAB = OUT / 'tables'; FIG = OUT / 'figures'
for d in (TAB, FIG):
    d.mkdir(parents=True, exist_ok=True)
LOG = open(OUT / 'run_log.txt', 'w', encoding='utf-8')
def log(*a):
    s = ' '.join(str(x) for x in a)
    print(s); LOG.write(s + '\n'); LOG.flush()

SUMMARY = {}
N = 10_000
FIRST_SEED = lambda k: 42 + k                     # S1..S4 -> 42..45
COL = ['#C73D24', '#1F599E', '#DE8C12', '#0A8570']  # S1..S4 (validated categorical palette)
MRK = ['o', 's', '^', 'D']
INK, MUTED, GRID = '#222222', '#6b6b6b', '#d9d9d9'

plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Liberation Serif', 'DejaVu Serif'],
                     'font.size': 10, 'axes.edgecolor': MUTED, 'axes.linewidth': 0.8,
                     'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.6,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'xtick.color': INK, 'ytick.color': INK, 'axes.labelcolor': INK,
                     'legend.frameon': False, 'savefig.dpi': 300, 'savefig.bbox': 'tight'})
def save(fig, name):
    fig.savefig(FIG / f'{name}.png'); fig.savefig(FIG / f'{name}.pdf'); plt.close(fig)
    log(f'  saved figure {name}')

t0 = time.time()
log('Governance Strength and AI Adoption - reproduction run')
log(f'Python {platform.python_version()} | NumPy {np.__version__} | SciPy {scipy.__version__} | pandas {pd.__version__} | Matplotlib {matplotlib.__version__}')

# =============================================================================== 1. main simulation
log('\n=== 1. First-order simulation (N = 10,000 per scenario, seeds 42-45) ===')
D = [simulate(k, N, FIRST_SEED(k)) for k in range(4)]

# ---- Table 3
rows = []
for var, name in [('PERF', 'Firm Performance'), ('INNOV', 'Innovation Performance'),
                  ('RISK', 'Risk Exposure'), ('ESG', 'ESG Performance')]:
    for k in range(4):
        x = D[k][var]; q = np.percentile(x, [5, 25, 50, 75, 95])
        rows.append([name, SCEN_LONG[k], x.mean(), x.std(ddof=1), *q])
T3 = pd.DataFrame(rows, columns=['Outcome', 'Scenario', 'Mean', 'SD', 'P5', 'P25', 'Median', 'P75', 'P95'])
T3.round(2).to_csv(TAB / 'table3_descriptives.csv', index=False)
log(T3.round(2).to_string(index=False))

# ---- Table 4
pairs = [(3, 0), (3, 1), (3, 2), (2, 0), (1, 0), (2, 1)]
rows = []
for a, b in pairs:
    x, y = D[a]['PERF'], D[b]['PERF']
    rows.append([f'{SCEN[a]} vs {SCEN[b]}', x.mean() - y.mean(), cohen_d(x, y), prob_superiority(x, y)])
T4 = pd.DataFrame(rows, columns=['Comparison', 'MeanDiff', 'CohenD', 'P_superiority'])
T4.round(4).to_csv(TAB / 'table4_pairwise.csv', index=False)
log('\nTable 4 (firm performance)'); log(T4.round(4).to_string(index=False))
H, pH = kruskal(*[D[k]['PERF'] for k in range(4)])
log(f'  model diagnostic only: Kruskal-Wallis H = {H:.0f}')
SUMMARY['kruskal_H'] = H

# ---- Table 5 + Supplementary S1 (same 10,000 draws per scenario)
vars6 = ['AI', 'GOV', 'INNOV', 'RISK', 'ESG', 'PERF']
Cs = np.array([np.corrcoef(np.vstack([D[k][v] for v in vars6])) for k in range(4)])
Cavg = Cs.mean(axis=0)
for k in range(4):
    pd.DataFrame(Cs[k], index=vars6, columns=vars6).round(3).to_csv(TAB / f'tableS1_{k+1}_corr_{SCEN[k]}.csv')
pd.DataFrame(Cavg, index=vars6, columns=vars6).round(3).to_csv(TAB / 'table5_corr_average.csv')
log('\nTable 5 (average within-scenario correlation, N = 10,000 per scenario)')
log(pd.DataFrame(Cavg, index=vars6, columns=vars6).round(3).to_string())

# ---- decompositions
A1, G1, G4 = AIR[0].mean(), GOVR[0].mean(), GOVR[3].mean()
dec_dir, dec_int = 100 * BASE.b2 * (G4 - G1), 100 * BASE.b3 * A1 * (G4 - G1)
m = {v: [D[k][v].mean() for k in range(4)] for v in ('INNOV', 'ESG', 'RISK', 'PERF')}
dI, dE, dR = m['INNOV'][2] - m['INNOV'][1], m['ESG'][2] - m['ESG'][1], m['RISK'][2] - m['RISK'][1]
cI, cE, cR = BASE.wI * dI, BASE.wE * dE, -BASE.wR * dR
wI_crit = lambda wE: (-dE * wE + dR * (1 - wE)) / (dI + dR)
log(f'\nS4-S1 innovation gap at scenario-mean inputs: direct governance {dec_dir:.2f} + interaction {dec_int:.2f} = {dec_dir+dec_int:.2f}'
    f'  (simulated gap {m["INNOV"][3]-m["INNOV"][0]:.2f})')
log(f'S3-S2 firm-performance gap: innovation {cI:+.2f}, ESG {cE:+.2f}, risk {cR:+.2f}, total {cI+cE+cR:+.2f}'
    f'  (simulated {m["PERF"][2]-m["PERF"][1]:+.2f})')
log(f'  with wR = 1 - wI - wE, S3 ranks above S2 iff wI > ({-dE:.2f} wE + {dR:.2f} (1 - wE)) / {dI+dR:.2f};'
    f' at wE = 0.30 the critical wI is {wI_crit(0.30):.3f}')
SUMMARY['decomp_S4S1_innov'] = dict(direct_governance=dec_dir, interaction=dec_int)
SUMMARY['decomp_S3S2_perf'] = dict(innovation=cI, esg=cE, risk=cR, total=cI + cE + cR,
                                   dI=dI, dE=dE, dR=dR, wI_crit_at_wE_0_30=wI_crit(0.30))

# =============================================================================== 2. Table 6 (deterministic policy space)
log('\n=== 2. Policy space (deterministic outputs, grid step 0.001) ===')
ax = np.round(np.arange(0, 1.0005, 0.001), 3)
AA, GG = np.meshgrid(ax, ax)                            # rows = G, columns = A
Y = {k: np.round(v, 9) for k, v in outcomes(AA, GG).items()}   # remove floating-point noise at exact boundaries
objectives = [('Risk < 10', Y['RISK'] < 10), ('Risk < 20', Y['RISK'] < 20),
              ('Innovation > 60', Y['INNOV'] > 60), ('Innovation > 75', Y['INNOV'] > 75),
              ('ESG > 65', Y['ESG'] > 65), ('Firm performance > 50', Y['PERF'] > 50),
              ('Firm performance > 55', Y['PERF'] > 55)]
A_at = [0.30, 0.55, 0.80, 1.00]
# Thresholds are reported as boundaries: every target is a strict inequality and each outcome is monotone in G at
# fixed A (innovation, ESG and firm performance increase with G; risk decreases), so the target is met exactly for
# G > G*(A).  G*(A) is found by bisection on the noise-free equations and rounded UP to three decimals, so the target
# holds for every G strictly above the reported value.  Marginal minima are computed in the same way.
def _f(name, A, G):
    y = outcomes(np.atleast_1d(np.asarray(A, float)), np.atleast_1d(np.asarray(G, float)))
    v = {'Risk': -y['RISK'], 'Innovation': y['INNOV'], 'ESG': y['ESG'], 'Firm performance': y['PERF']}[name]
    return np.round(v, 9)                                # remove floating-point noise at exact boundaries
def g_star(name, T, A, it=60):
    A = np.atleast_1d(np.asarray(A, float)); tgt = -T if name == 'Risk' else T
    ok_top = _f(name, A, np.ones_like(A)) > tgt
    ok_bot = _f(name, A, np.zeros_like(A)) > tgt
    lo, hi = np.zeros_like(A), np.ones_like(A)
    for _ in range(it):
        mid = (lo + hi) / 2; m = _f(name, A, mid) > tgt
        hi = np.where(m, mid, hi); lo = np.where(m, lo, mid)
    g = np.where(ok_bot, 0.0, hi); g = np.where(ok_top, g, np.nan)
    return np.ceil(np.round(g, 9) * 1000) / 1000
targets = [('Risk', 10), ('Risk', 20), ('Innovation', 60), ('Innovation', 75), ('ESG', 65),
           ('Firm performance', 50), ('Firm performance', 55)]
Agrid = np.round(np.arange(0, 1.00001, 1e-5), 5)
rows, checks = [], []
for (name, T), (oname, msk) in zip(targets, objectives):
    gA = g_star(name, T, Agrid)
    feas = ~np.isnan(gA)
    minA = np.ceil(Agrid[feas][0] * 1000) / 1000 if feas.any() else np.nan
    minG = np.nanmin(gA) if feas.any() else np.nan
    req = [float(g_star(name, T, a)[0]) for a in A_at]
    rows.append([oname, 100 * msk.mean(), minA, minG, *req])
    for a, g in zip(A_at, req):            # substitution check: target met just above the boundary, not at G* - 0.001
        if not np.isnan(g):
            above = float(_f(name, a, min(g + 0.001, 1.0))[0]); below = float(_f(name, a, max(g - 0.001, 0.0))[0])
            tgt = -T if name == 'Risk' else T
            checks.append([oname, a, g, abs(above) if name == 'Risk' else above, (above > tgt) or g >= 1.0,
                           (g == 0.0) or not (below > tgt)])
T6 = pd.DataFrame(rows, columns=['Objective', 'Share_of_design_space_pct', 'Min_A_any_G', 'Min_G_any_A',
                                 'G_boundary_at_A_0.30', 'G_boundary_at_A_0.55', 'G_boundary_at_A_0.80', 'G_boundary_at_A_1.00'])
T6.round(3).to_csv(TAB / 'table6_policy_space.csv', index=False)
log(T6.round(3).to_string(index=False))
CH = pd.DataFrame(checks, columns=['Objective', 'A', 'G_boundary', 'outcome_at_G_plus_0.001', 'met_above', 'not_met_below'])
CH.round(4).to_csv(TAB / 'table6_substitution_check.csv', index=False)
log(f'  substitution check: target met just above every boundary: {bool(CH.met_above.all())}; '
    f'not met just below: {bool(CH.not_met_below.all())}')
log(f'  risk targets T <= rho*100 = {BASE.rho*100:.0f} are unattainable for any G; '
    f'Eq. (6) is feasible only where A < (a2 + T/100)/a1')

# =============================================================================== 3. Second-order Monte Carlo
log('\n=== 3. Second-order Monte Carlo (500 outer draws x 2,000 inner draws, constrained weights) ===')
def second_order(n_out, lit, base_seed, extra=None, n_in=2000):
    best, gap, used = np.zeros(n_out, int), np.zeros(n_out), []
    for j in range(n_out):
        rng = np.random.default_rng([base_seed, j])
        p = draw_params(rng, lit)
        opt = extra(rng) if extra else BASE_OPT
        mp = np.array([simulate(k, n_in, [base_seed, j, k], p, opt)['PERF'].mean() for k in range(4)])
        best[j] = mp.argmax(); gap[j] = mp[3] - np.delete(mp, 3).max()
        used.append({**asdict(p), **{f'opt_{k}': v for k, v in asdict(opt).items() if k != 'sig'}})
    return best, gap, pd.DataFrame(used)

best, gap, used = second_order(500, LIT, 5000)
cnt = np.bincount(best, minlength=4)
log(f'  winners S1..S4: {cnt.tolist()} ; S4 margin min {gap.min():.1f} mean {gap.mean():.1f} max {gap.max():.1f}')
log(f'  weights: max |sum-1| = {np.abs(used[["wI","wE","wR"]].sum(axis=1)-1).max():.1e}; wR in [{used.wR.min():.3f}, {used.wR.max():.3f}]')
used.round(4).to_csv(TAB / 'secondorder_parameter_draws.csv', index=False)
SUMMARY['second_order'] = dict(winners=cnt.tolist(), margin_min=gap.min(), margin_mean=gap.mean(), margin_max=gap.max())

# =============================================================================== 4. Appendix B.1 noise sensitivity
log('\n=== 4. Appendix B.1 noise sensitivity ===')
rows = []
for mult in [0.25, 0.5, 1, 2, 3, 5, 8, 12, 20, 30]:
    opt = Options(sig=tuple(s * mult for s in BASE_OPT.sig))
    Dm = [simulate(k, N, FIRST_SEED(k), opt=opt) for k in range(4)]
    mp = np.array([d['PERF'].mean() for d in Dm]); o = mp.argsort()[::-1]
    x, y = Dm[o[0]]['PERF'], Dm[o[1]]['PERF']
    p5, p95 = np.percentile(x, 5), np.percentile(y, 95)
    rows.append([mult, SCEN[o[0]], SCEN[o[1]], cohen_d(x, y), p5, p95, p5 > p95, prob_superiority(x, y), *mp])
TB1 = pd.DataFrame(rows, columns=['Noise_mult', 'Winner', 'Second', 'CohenD', 'P5_winner', 'P95_second', 'Central90_separated', 'P_superiority',
                                'Mean_PERF_S1', 'Mean_PERF_S2', 'Mean_PERF_S3', 'Mean_PERF_S4'])
TB1.round(3).to_csv(TAB / 'tableB1_noise.csv', index=False)
log(TB1.round(3).to_string(index=False))

# =============================================================================== 5. Appendix B.2 structural stress
log('\n=== 5. Appendix B.2 structural stress (500 draws each) ===')
stress = [('Baseline (all signs fixed)', LIT, None),
          ('Interaction b3 centred on zero', {**LIT, 'b3': (-0.25, 0.0, 0.25)}, None),
          ('AI may reduce risk (a1 may be < 0)', {**LIT, 'a1': (-0.20, 0.20, 0.60)}, None),
          ('Governance cost on innovation', LIT, lambda r: Options(kI=tri(r, (0.0, 0.15, 0.35)))),
          ('All three jointly', {**LIT, 'b3': (-0.25, 0.0, 0.25), 'a1': (-0.20, 0.20, 0.60)},
           lambda r: Options(kI=tri(r, (0.0, 0.15, 0.35))))]
rows = []
for name, lit, extra in stress:
    b, g, _ = second_order(500, lit, 5000, extra)
    rows.append([name, 100 * np.mean(b == 3), g.mean(), g.min()])
    log(f'  {name:38s} S4 wins {100*np.mean(b==3):5.1f}%  mean margin {g.mean():5.1f}  min margin {g.min():5.1f}')
TB2 = pd.DataFrame(rows, columns=['Relaxation', 'S4_wins_pct', 'Mean_margin', 'Min_margin'])
TB2.round(2).to_csv(TAB / 'tableB2_stress.csv', index=False)

# =============================================================================== 6. Appendix B.3 sweeps
log('\n=== 6. Appendix B.3 breaking-point sweeps (first order, N = 10,000) ===')
def sweep(levels, mk):
    out = []
    for lv in levels:
        mp = np.array([simulate(k, N, FIRST_SEED(k), opt=mk(lv))['PERF'].mean() for k in range(4)])
        out.append([lv, *mp, SCEN[mp.argmax()], mp[3] - np.delete(mp, 3).max()])
    return pd.DataFrame(out, columns=['level', 'S1', 'S2', 'S3', 'S4', 'winner', 'S4_margin'])
SW = {r'(a) inverted-U, $\lambda$': sweep([0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0], lambda v: Options(lam=v)),
      r'(b) governance cost on innovation, $\kappa_I$': sweep([0, 0.1, 0.2, 0.3, 0.5, 0.7, 1.0], lambda v: Options(kI=v)),
      r'(c) governance cost on performance, $\kappa_P$': sweep(list(np.round(np.arange(0, 1.0001, 0.05), 2)), lambda v: Options(kP=v)),
      r'(d) overlapping boundaries, $w$': sweep([0, 0.25, 0.5, 1.0, 2.0, 4.0], lambda v: Options(widen=v)),
      r'(e) A-G correlation, $\rho_{AG}$': sweep([-0.7, -0.3, 0.0, 0.3, 0.7], lambda v: Options(rho_AG=v))}
for name, df in SW.items():
    log(f'  {name}'); log(df.round(2).to_string(index=False))
    df.round(3).to_csv(TAB / f'figure5_sweep_{name[1]}.csv', index=False)
c = SW[r'(c) governance cost on performance, $\kappa_P$']
i0 = np.where(c.S4_margin.values < 0)[0][0]
kP_cross = np.interp(0, [c.S4_margin.values[i0], c.S4_margin.values[i0 - 1]], [c.level.values[i0], c.level.values[i0 - 1]])
log(f'  S4 margin crosses zero at kappa_P = {kP_cross:.3f}; first winner after S4: {c.winner.values[i0]}')
SUMMARY['kappaP_crossing'] = kP_cross

# =============================================================================== 7. Appendix B.4 aggregation rules
log('\n=== 7. Appendix B.4 alternative aggregation rules (same draws, no extra noise) ===')
schemes = [('Baseline (0.50/0.30/0.20)', (0.50, 0.30, 0.20)), ('Equal (1/3 each)', (1/3, 1/3, 1/3)),
           ('ESG-dominant (0.25/0.55/0.20)', (0.25, 0.55, 0.20)), ('Risk-dominant (0.25/0.25/0.50)', (0.25, 0.25, 0.50)),
           ('Innovation-dominant (0.60/0.20/0.20)', (0.60, 0.20, 0.20)), ('Non-compensatory (min rule)', None)]
rows = []
for name, w in schemes:
    if w is None:
        mp = np.array([np.minimum.reduce([d['INNOV'], d['ESG'], 100 - d['RISK']]).mean() for d in D])
    else:
        mp = np.array([np.clip(w[0] * d['INNOV'] + w[1] * d['ESG'] - w[2] * d['RISK'], 0, 100).mean() for d in D])
    o = mp.argsort()[::-1]
    rows.append([name, *mp, SCEN[o[0]], mp[o[0]] - mp[o[1]]])
TB3 = pd.DataFrame(rows, columns=['Aggregation', 'S1', 'S2', 'S3', 'S4', 'Winner', 'Margin'])
TB3.round(2).to_csv(TAB / 'tableB3_aggregation.csv', index=False)
log(TB3.round(1).to_string(index=False))

# =============================================================================== 8. Appendix B.5 combined adversarial MC
log('\n=== 8. Appendix B.5 combined adversarial Monte Carlo (800 draws) ===')
LIT5 = {**LIT, 'b3': (-0.25, 0.0, 0.25), 'a1': (-0.20, 0.20, 0.60), 'bgov': (0.55, 0.80, 0.95)}
def adv_opt(r):
    return Options(lam=r.uniform(0, 1.5), kI=tri(r, (0.0, 0.20, 0.60)), kP=tri(r, (0.0, 0.10, 0.30)),
                   rho_AG=r.uniform(-0.6, 0.6), widen=r.uniform(0, 2.0))
b5, g5, used5 = second_order(800, LIT5, 7000, adv_opt)
cnt5 = np.bincount(b5, minlength=4)
log(f'  winners S1..S4: {cnt5.tolist()} ; S4 first in {100*np.mean(b5==3):.1f}% ; margin min {g5.min():.1f} mean {g5.mean():.1f} max {g5.max():.1f}')
used5.round(4).to_csv(TAB / 'tableB5_adversarial_draws.csv', index=False)
SUMMARY['adversarial'] = dict(winners=cnt5.tolist(), s4_pct=100 * np.mean(b5 == 3), margin_min=g5.min(),
                              margin_mean=g5.mean(), margin_max=g5.max())

# =============================================================================== 9. Appendix B.6 reversals in the admissible space
log('\n=== 9. Appendix B.6 ranking reversals within the admissible parameter space ===')
def _means(p, n, seed):
    return np.array([simulate(k, n, [*seed, k], p, BASE_OPT)['PERF'].mean() for k in range(4)])
def _uniform(rng):
    d = {k: rng.uniform(lo, hi) for k, (lo, mode, hi) in LIT.items()}
    while True:
        wI, wE = rng.uniform(W_I[0], W_I[2]), rng.uniform(W_E[0], W_E[2]); wR = 1 - wI - wE
        if W_R[0] <= wR <= W_R[1]: return Params(**d, wI=wI, wE=wE, wR=wR)
ADV = {'b1': 'lo', 'b3': 'lo', 'a1': 'hi', 'a2': 'lo'}
def _subbox(rng, f):
    d = {}
    for k, (lo, mode, hi) in LIT.items():
        span = (hi - lo) * f
        d[k] = (rng.uniform(lo, lo + span) if ADV[k] == 'lo' else rng.uniform(hi - span, hi)) if k in ADV else rng.uniform(lo, hi)
    while True:
        wI = rng.uniform(0.40, 0.40 + 0.20 * f); wR = rng.uniform(0.30 - 0.20 * f, 0.30); wE = 1 - wI - wR
        if W_E[0] <= wE <= W_E[2]: return Params(**d, wI=wI, wE=wE, wR=wR)
def _summ(label, M, n_in):
    w = M.argmax(1); g = M[:, 3] - np.delete(M, 3, 1).max(1)
    return [label, len(M), n_in, 100 * np.mean(w == 3), int(np.sum(w == 1)), g.min(), np.median(g)]
rowsB6, detail = [], {}
rowsB6.append(['Triangular distributions (Section 4.5)', len(gap), 2000, 100 * np.mean(best == 3), int(np.sum(best == 1)), gap.min(), np.median(gap)])
MU = np.array([_means(_uniform(np.random.default_rng([9000, j])), 1000, [9000, j]) for j in range(5000)])
rowsB6.append(_summ('Uniform over the admissible box', MU, 1000))
keys = list(LIT); W_V = [(0.4, 0.3), (0.4, 0.4), (0.5, 0.4), (0.6, 0.3), (0.6, 0.2), (0.5, 0.2)]
corners, MC = [], []
for bits in itertools.product([0, 1], repeat=len(keys)):
    d = {k: (LIT[k][0] if b == 0 else LIT[k][2]) for k, b in zip(keys, bits)}
    for wI, wE in W_V:
        p = Params(**d, wI=wI, wE=wE, wR=round(1 - wI - wE, 10)); corners.append(asdict(p)); MC.append(_means(p, 2000, [9100]))
MC = np.array(MC); rowsB6.append(_summ('All corners of the admissible box', MC, 2000))
CD = pd.DataFrame(corners); CD['winner'] = [SCEN[i] for i in MC.argmax(1)]; CD['S4_margin'] = MC[:, 3] - np.delete(MC, 3, 1).max(1)
CD.round(4).to_csv(TAB / 'tableB4_corners.csv', index=False)
lose = CD[CD.winner != 'S4']
common = {k: lose[k].unique().tolist() for k in list(LIT) + ['wI', 'wE', 'wR'] if lose[k].nunique() == 1}
log(f'  reversing corners: {len(lose)} of {len(CD)}; parameters fixed in all of them: {common}')
for f in (0.10, 0.20, 0.30):
    MS = np.array([_means(_subbox(np.random.default_rng([9200, int(f * 100), j]), f), 1000, [9200, int(f * 100), j]) for j in range(1000)])
    rowsB6.append(_summ(f'Adverse sub-box, outer {int(f*100)}% of each key range', MS, 1000))
pc = Params(b1=0.51, b2=0.06, b3=0.06, a1=0.79, a2=0.31, rho=0.03, bgov=0.85, bai=0.06, gamma=29.0, wI=0.41, wE=0.30, wR=0.29)
mpc = np.array([simulate(k, 300000, FIRST_SEED(k), pc, BASE_OPT)['PERF'].mean() for k in range(4)])
rowsB6.append(['Reviewer specification (single point)', 1, 300000, 100.0 * (mpc.argmax() == 3), int(mpc.argmax() == 1),
               mpc[3] - np.delete(mpc, 3).max(), mpc[3] - np.delete(mpc, 3).max()])
TB4 = pd.DataFrame(rowsB6, columns=['Sampling', 'Parameter_sets', 'Inner_draws', 'S4_first_pct', 'S2_first_count', 'S4_margin_min', 'S4_margin_median'])
TB4.round(3).to_csv(TAB / 'tableB4_reversals.csv', index=False)
log(TB4.round(2).to_string(index=False))
log(f'  reviewer specification, mean firm performance S1..S4 (300,000 draws): {np.round(mpc, 2).tolist()}')
SUMMARY['reversals'] = dict(table=TB4.round(3).to_dict('records'), corners_common=common, reviewer_spec_means=mpc.round(3).tolist())

# =============================================================================== figures
log('\n=== Figures ===')
# Figure 2: innovation vs firm performance (means +/- 1 SD)
fig, axf = plt.subplots(figsize=(6.3, 4.6))
for k in range(4):
    mi, mp_ = D[k]['INNOV'].mean(), D[k]['PERF'].mean(); si, sp = D[k]['INNOV'].std(ddof=1), D[k]['PERF'].std(ddof=1)
    axf.errorbar(mi, mp_, xerr=si, yerr=sp, fmt=MRK[k], color=COL[k], ms=9, mec='white', mew=1.2,
                 elinewidth=1.2, capsize=3, label=SCEN_LONG[k], zorder=3)
    axf.annotate(SCEN[k], (mi, mp_), xytext=(9, 6), textcoords='offset points', color=INK, fontsize=10, fontweight='bold')
axf.set_xlabel('Innovation performance (0–100)'); axf.set_ylabel('Firm performance (0–100)')
axf.set_xlim(20, 95); axf.set_ylim(20, 72); axf.legend(loc='upper left', fontsize=9)
axf.text(0.99, 0.02, 'Markers: means; bars: ±1 SD', transform=axf.transAxes, ha='right', fontsize=8.5, color=MUTED)
save(fig, 'figure2_innovation_vs_performance')

# Figure 3: firm-performance distributions
fig, axf = plt.subplots(figsize=(6.3, 4.4))
bp = axf.boxplot([D[k]['PERF'] for k in range(4)], whis=(5, 95), showfliers=False, widths=0.5, patch_artist=True,
                 medianprops=dict(color=INK, lw=1.6))
for k, b in enumerate(bp['boxes']):
    b.set(facecolor='white', edgecolor=COL[k], lw=1.6)
for k in range(4):
    for part in ('whiskers', 'caps'):
        for ln in bp[part][2 * k:2 * k + 2]:
            ln.set(color=COL[k], lw=1.2)
    mp_ = D[k]['PERF'].mean()
    axf.plot(k + 1, mp_, 'D', color=COL[k], mec='white', ms=7, zorder=3)
    axf.text(k + 1.3, mp_, f'{mp_:.1f}', va='center', fontsize=9.5, color=INK)
axf.set_xticks(range(1, 5), SCEN_LONG, fontsize=9); axf.set_ylabel('Firm performance (0–100)'); axf.set_ylim(15, 80)
axf.text(0.01, 0.98, 'Box: IQR · line: median · whiskers: P5–P95 · diamond: mean', transform=axf.transAxes, va='top', fontsize=8.5, color=MUTED)
save(fig, 'figure3_performance_distributions')

# Figure 4: average within-scenario correlation matrix (diverging: two hues + neutral midpoint)
from matplotlib.colors import LinearSegmentedColormap
cmap = LinearSegmentedColormap.from_list('div', ['#B2312A', '#F7F7F7', '#1F4E9E'])
fig, axf = plt.subplots(figsize=(5.6, 4.8))
axf.grid(False)
im = axf.imshow(Cavg, cmap=cmap, vmin=-1, vmax=1)
for i in range(6):
    for j in range(6):
        v = Cavg[i, j]
        txt = '–' if {vars6[i], vars6[j]} == {'AI', 'GOV'} else f'{v:.2f}'.replace('-0.00', '0.00')
        axf.text(j, i, txt, ha='center', va='center', fontsize=9.5, color='white' if abs(v) > 0.55 else INK)
axf.set_xticks(range(6), vars6); axf.set_yticks(range(6), vars6); axf.tick_params(length=0)
for s in axf.spines.values(): s.set_visible(False)
cb = fig.colorbar(im, ax=axf, fraction=0.046, pad=0.04); cb.set_label('Pearson r'); cb.outline.set_visible(False)
save(fig, 'figure4_correlation_matrix')

# Figure B2: second-order Monte Carlo (Section 4.5, Appendix B.2)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(8.6, 3.6), gridspec_kw=dict(wspace=0.32))
a1.bar(range(4), cnt, color=COL, width=0.6)
for k in range(4):
    a1.text(k, cnt[k] + 8, str(cnt[k]), ha='center', fontsize=10, color=INK)
a1.set_xticks(range(4), SCEN); a1.set_ylim(0, 560); a1.set_ylabel('Number of parameter draws')
a1.set_title('(a) Best-performing scenario', loc='left', fontsize=10)
a2.hist(gap, bins=30, color=COL[3], edgecolor='white', lw=0.6)
a2.axvline(gap.mean(), color=INK, ls='--', lw=1.2)
a2.text(gap.mean() + 0.3, a2.get_ylim()[1] * 0.92, f'mean = {gap.mean():.1f}', fontsize=9, color=INK)
a2.set_xlabel('S4 advantage over second-best scenario (points)'); a2.set_ylabel('Number of parameter draws')
a2.set_title('(b) Distribution of the S4 advantage', loc='left', fontsize=10)
save(fig, 'figureB2_second_order_mc')

# Figure 6: governance threshold curves (sequential ramp for the ordered targets)
fig, axf = plt.subplots(figsize=(6.3, 4.6))
ramp = ['#9DB9E0', '#6B93CC', '#3D6CB3', '#173F82']
ai = np.linspace(0, 1, 401)
for T, cc in zip([10, 15, 20, 25], ramp):
    g = np.maximum(0, (BASE.a1 * ai - T / 100) / BASE.a2)
    ok = g <= 1
    axf.plot(100 * ai[ok], 100 * g[ok], color=cc, lw=2, label=f'Risk < {T}')
for k in range(4):
    y = 100 * GOVR[k].mean()
    axf.fill_between(100 * AIR[k], y - 1.3, y + 1.3, color=COL[k], alpha=0.9, lw=0, zorder=3)
    axf.text(100 * AIR[k].mean(), y + 3.2, SCEN[k], ha='center', fontsize=10, fontweight='bold', color=INK)
axf.set_xlim(0, 100); axf.set_ylim(0, 105)
axf.set_xlabel('AI adoption A (%)'); axf.set_ylabel('Minimum governance strength G (%)')
axf.legend(loc='upper left', bbox_to_anchor=(1.01, 1.0), fontsize=9, title='Deterministic\nrisk target', title_fontsize=9)
save(fig, 'figure6_governance_thresholds')

# Figure B1: noise sensitivity (two panels, one axis each)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(8.6, 3.4), gridspec_kw=dict(wspace=0.32))
a1.plot(TB1.Noise_mult, TB1.CohenD, '-o', color=COL[1], ms=5)
a1.axhline(0.8, color=MUTED, ls=':', lw=1); a1.text(0.27, 0.9, 'd = 0.8', fontsize=8.5, color=MUTED)
a1.set_xscale('log'); a1.set_xlabel('Noise multiplier m'); a1.set_ylabel("Cohen's d (S4 vs second-best)")
a1.set_title("(a) Effect size", loc='left', fontsize=10)
a2.plot(TB1.Noise_mult, TB1.P_superiority, '-s', color=COL[3], ms=5)
a2.set_xscale('log'); a2.set_ylim(0.45, 1.02); a2.set_xlabel('Noise multiplier m'); a2.set_ylabel('P(S4 draw > second-best draw)')
a2.set_title('(b) Probability of superiority', loc='left', fontsize=10)
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator
for a_ in (a1, a2):
    a_.xaxis.set_major_locator(FixedLocator([0.25, 0.5, 1, 2, 5, 10, 30])); a_.xaxis.set_major_formatter(FixedFormatter(['0.25', '0.5', '1', '2', '5', '10', '30'])); a_.xaxis.set_minor_locator(NullLocator())
save(fig, 'figureB1_noise_sensitivity')

# Figure 5: limits of rank robustness (breaking-point sweeps and combined adversarial MC)
fig, axs = plt.subplots(2, 3, figsize=(10, 6.2), gridspec_kw=dict(wspace=0.32, hspace=0.45))
for axp, (name, df) in zip(axs.flat, SW.items()):
    axp.plot(df.level, df.S4_margin, '-o', color=COL[3], ms=4)
    axp.axhline(0, color=COL[0], ls='--', lw=1)
    axp.set_title(name, loc='left', fontsize=9.5); axp.set_xlabel('level'); axp.set_ylabel('S4 margin (points)')
axp = axs.flat[5]
axp.hist(g5, bins=40, color=COL[3], edgecolor='white', lw=0.5)
axp.axvline(0, color=COL[0], ls='--', lw=1)
axp.set_title(f'(f) combined adversarial: S4 first in {100*np.mean(b5==3):.1f}%', loc='left', fontsize=9.5)
axp.set_xlabel('S4 margin over second-best (points)'); axp.set_ylabel('Number of draws')
save(fig, 'figure5_breaking_points')

json.dump(SUMMARY, open(OUT / 'summary.json', 'w'), indent=2, default=float)
log(f'\nDone in {time.time()-t0:.0f} s.')

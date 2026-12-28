# Reproducibility package

**Governance Strength and AI Adoption: A Monte Carlo Simulation of Innovation, Risk, and ESG Performance**
Badea, D.; Voipan, A.E.; Bucovetchi, O. — manuscript submitted to *World* (MDPI), world-4742010.

This repository contains the single reference implementation of the model. One command regenerates
every table and figure reported in the manuscript and in Supplementary Material S1.

## Requirements
The reported results were produced with Python 3.13, NumPy 2.5, SciPy 1.18, pandas 3.0 and Matplotlib 3.11.
Python 3.10 or later with the packages in `requirements.txt`:

```bash
pip install -r requirements.txt
```

## How to reproduce
```bash
python run_all.py
```
The run takes about 10–20 seconds and writes:

| Output | Manuscript item |
|---|---|
| `results/tables/table3_descriptives.csv` | Table 3 |
| `results/tables/table4_pairwise.csv` | Table 4 (mean differences, Cohen's d, probabilities of superiority) |
| `results/tables/table5_corr_average.csv`, `tableS1_*.csv` | Table 5 and Supplementary Tables S1.1–S1.4 |
| `results/tables/table6_policy_space.csv` | Table 6 (equality boundaries of the strict targets, rounded up to three decimals) |
| `results/tables/table6_substitution_check.csv` | Table 6: each boundary substituted back into the model equations (target met 0.001 above, not met 0.001 below) |
| `results/tables/secondorder_parameter_draws.csv` | Section 4.5 and Figure B2 (all 500 parameter draws) |
| `results/tables/tableB1_noise.csv` | Table B1 and Supplementary Table S2 (scenario means under each noise multiplier) |
| `results/tables/tableB2_stress.csv` | Table B2 |
| `results/tables/figure5_sweep_*.csv` | Figure 5 (a)–(e) |
| `results/tables/tableB3_aggregation.csv` | Table B3 |
| `results/tables/tableB4_reversals.csv`, `tableB4_corners.csv` | Table B4 and Appendix B.6 (ranking within the admissible parameter space: uniform sampling, all 3,072 corners, adverse sub-boxes) |
| `results/tables/tableB5_adversarial_draws.csv` | Appendix B.5 and Figure 5 (f) (all 800 parameter draws) |
| `results/figures/figure2_*` … `figure6_*`, `figureB1_*`, `figureB2_*` | Figures 2–6, B1, B2 (PNG 300 dpi and PDF); Figure 5 is `figure5_breaking_points`, Figure B2 is `figureB2_second_order_mc` |
| `results/run_log.txt`, `results/summary.json` | Full numerical log of the run |

Figure 1 (conceptual structural pathway diagram) contains no simulated data; it is drawn by `python make_figure1.py`.

## Model
The model is implemented in `govmc/model.py`; its docstring states every equation, including the order of
noise addition, scaling and truncation. In brief, noise is added after the deterministic part has been put on
its reporting scale (0–100 for innovation, ESG and firm performance; 0–1 for risk, which is then multiplied by
100), and each output is truncated to its admissible range. Baseline noise: σ_I = σ_E = σ_P = 2 points,
σ_R = 0.02 on the 0–1 scale (2 points on the reported risk scale).

The firm-performance weights in all second-order analyses are drawn jointly: w_I ~ Tri(0.40, 0.50, 0.60) and
w_E ~ Tri(0.20, 0.30, 0.40) are accepted only if w_R = 1 − w_I − w_E lies in [0.10, 0.30], so the weights
always sum to one and respect the ranges of Table 2.

## Random-number seeds
All random numbers come from `numpy.random.default_rng` (PCG64):
- first-order simulation: seed `42 + k` for scenario k = 0..3 (S1..S4), 10,000 draws per scenario;
  the same seeds are reused in Appendix B.1, B.3 and B.4 (common random numbers);
- second-order Monte Carlo (Section 4.5, Appendix B.2): outer draw j uses seed `[5000, j]`, inner draws for
  scenario k use `[5000, j, k]`, 2,000 inner draws per scenario;
- combined adversarial Monte Carlo (Appendix B.5): `[7000, j]` and `[7000, j, k]`;
- admissible-space analysis (Appendix B.6): uniform draws `[9000, j]`, corners `[9100, k]`, adverse sub-boxes `[9200, f, j]`.

## History
Earlier versions of this repository contained MATLAB scripts (`legacy_matlab/`). They are superseded by this
Python implementation, which is the only code used for the reported results.

## License
MIT (see `LICENSE`).

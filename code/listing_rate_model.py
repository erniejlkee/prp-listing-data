#!/usr/bin/env python3
"""
Prototype: jurisdictional (state-level) random-effects model of NPL listing
intensity among TSDFs, with empirical-Bayes shrinkage.

This is the *administrative / jurisdictional* layer of the statistical model
described in the report chapter "Estimating the Listing Probability from Public
Records."  It fits a beta-binomial random-effects model

        y_s | p_s ~ Binomial(n_s, p_s),     p_s ~ Beta(a, b),

where for each state s, n_s is the count of TSDF-type facilities and y_s is the
count of NPL final-listing sites.  The between-state spread of p_s (the Beta
variance) is an empirical estimate of the administrative/jurisdictional variance
term  Var(E[p_i | R_i])  in the report's variance decomposition.  The
within-state, site-level *technical* component  E[Var(p_i | R_i)]  is NOT fit
here -- it requires the site-level covariate join (RCRAInfo/FRS/hydrogeology),
which is scaffolded separately (see `summarize_hrs_features`).

Dependencies: pandas, numpy, matplotlib (no scipy / statsmodels required).

CAVEATS (read these): y_s counts NPL final sites by state, not specifically
NPL-listed TSDFs, and the TSDF denominator is not perfectly contemporaneous with
the NPL window.  The ratio is therefore a *jurisdictional listing intensity*
proxy, suitable for demonstrating the hierarchical machinery -- NOT a validated
per-facility listing probability.
"""
from __future__ import annotations
import io
import math
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parent.parent          # the chwmeg/ folder
OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(exist_ok=True)

TSDF_XLSX = BASE / "python" / "mnt" / "data" / "tdfs sites.xlsx"
NPL_XLSX = BASE / "python" / "Filtered_NPL_Status_Totals.xlsx"
HRS_DIR = BASE / "pdfAnalysis" / "output"


# ----------------------------------------------------------------------
# Data loading (read bytes first; tolerant of cloud-sync file locks)
# ----------------------------------------------------------------------
def read_xlsx(path: Path, sheet=0) -> pd.DataFrame:
    with open(path, "rb") as f:
        data = f.read()
    return pd.read_excel(io.BytesIO(data), sheet_name=sheet)


def load_counts() -> pd.DataFrame:
    """Return per-state n (TSDF count) and y (NPL count), inner-joined on state."""
    tsdf = read_xlsx(TSDF_XLSX, "Facility Data")
    n_s = (tsdf.dropna(subset=["State"])
                .assign(State=lambda d: d["State"].astype(str).str.strip().str.upper())
                .groupby("State").size().rename("n_tsdf"))

    npl = read_xlsx(NPL_XLSX)
    ycol = [c for c in npl.columns if c != "State"][0]
    y_s = (npl.dropna(subset=["State"])
              .assign(State=lambda d: d["State"].astype(str).str.strip().str.upper())
              .groupby("State")[ycol].sum().rename("y_npl"))

    df = pd.concat([n_s, y_s], axis=1)
    df["y_npl"] = df["y_npl"].fillna(0).astype(int)
    df = df.dropna(subset=["n_tsdf"])
    df["n_tsdf"] = df["n_tsdf"].astype(int)
    # keep the 50 states + DC scale; drop tiny/degenerate territories with n < 5
    df = df[df["n_tsdf"] >= 5].copy()
    df["raw_rate"] = df["y_npl"] / df["n_tsdf"]
    return df.sort_index()


# ----------------------------------------------------------------------
# Beta-binomial empirical Bayes
# ----------------------------------------------------------------------
def _logbeta(x: float, y: float) -> float:
    return math.lgamma(x) + math.lgamma(y) - math.lgamma(x + y)


def betabinom_loglik(a: float, b: float, n: np.ndarray, y: np.ndarray) -> float:
    ll = 0.0
    lB_ab = _logbeta(a, b)
    for ni, yi in zip(n, y):
        logC = math.lgamma(ni + 1) - math.lgamma(yi + 1) - math.lgamma(ni - yi + 1)
        ll += logC + _logbeta(yi + a, ni - yi + b) - lB_ab
    return ll


def fit_betabinom(n: np.ndarray, y: np.ndarray):
    """MLE of (a, b) via grid search over (mean mu, concentration kappa), refined."""
    mu0 = max(y.sum() / n.sum(), 1e-4)
    best = None
    # coarse then fine search over logit(mu) and log10(kappa)
    grids = [
        (np.linspace(math.log(mu0 / (1 - mu0)) - 2.0, math.log(mu0 / (1 - mu0)) + 2.0, 41),
         np.linspace(0.0, 6.0, 41)),
    ]
    for _ in range(3):
        lmu_grid, lkap_grid = grids[-1]
        for lmu in lmu_grid:
            mu = 1.0 / (1.0 + math.exp(-lmu))
            for lkap in lkap_grid:
                kappa = 10.0 ** lkap
                a, b = mu * kappa, (1 - mu) * kappa
                if a <= 0 or b <= 0:
                    continue
                ll = betabinom_loglik(a, b, n, y)
                if best is None or ll > best[0]:
                    best = (ll, mu, kappa, a, b, lmu, lkap)
        # refine around current best
        _, mu, kappa, a, b, lmu, lkap = best
        span_mu = (lmu_grid[1] - lmu_grid[0]) * 3
        span_kap = (lkap_grid[1] - lkap_grid[0]) * 3
        grids.append((np.linspace(lmu - span_mu, lmu + span_mu, 41),
                      np.linspace(max(0.0, lkap - span_kap), lkap + span_kap, 41)))
    ll, mu, kappa, a, b, *_ = best
    return dict(a=a, b=b, mu=mu, kappa=kappa, loglik=ll)


def posterior_summary(df: pd.DataFrame, a: float, b: float, draws: int = 20000, seed: int = 7):
    """Empirical-Bayes posterior Beta(a+y, b+n-y) per state; MC credible intervals."""
    rng = np.random.default_rng(seed)
    means, los, his = [], [], []
    for n_i, y_i in zip(df["n_tsdf"].values, df["y_npl"].values):
        post = rng.beta(a + y_i, b + n_i - y_i, size=draws)
        means.append((a + y_i) / (a + b + n_i))
        lo, hi = np.percentile(post, [5, 95])
        los.append(lo); his.append(hi)
    out = df.copy()
    out["post_mean"] = means
    out["post_lo"] = los
    out["post_hi"] = his
    return out


# ----------------------------------------------------------------------
# Site-level feature scaffolding from the HRS extractions (positives seed)
# ----------------------------------------------------------------------
def summarize_hrs_features() -> pd.DataFrame:
    """Parse the HRS site-score extractions into a tidy positives feature table.

    Demonstrates the site-level covariates (HRS pathway scores) that the
    technical layer of the model would use.  These are the labeled POSITIVES;
    the negative population's site-level covariates are not yet assembled.
    """
    rows = []
    if not HRS_DIR.exists():
        return pd.DataFrame()
    for fp in sorted(HRS_DIR.glob("*.xlsx")):
        site = fp.stem
        try:
            first = read_xlsx(fp, 0)
        except Exception:
            continue
        # the score-summary table has a label column plus S / S2 columns
        label_col = first.columns[0]
        text = " ".join(str(v) for v in first[label_col].tolist())
        rows.append(dict(site=site,
                         has_groundwater="Ground Water" in text,
                         has_surface_water="Surface Water" in text,
                         has_soil="Soil Exposure" in text,
                         has_air="Air Migration" in text,
                         tables=len(pd.ExcelFile(io.BytesIO(open(fp, "rb").read())).sheet_names)))
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------
def main():
    df = load_counts()
    n = df["n_tsdf"].values.astype(float)
    y = df["y_npl"].values.astype(float)

    fit = fit_betabinom(n, y)
    a, b = fit["a"], fit["b"]
    pop_mean = a / (a + b)
    between_var = a * b / ((a + b) ** 2 * (a + b + 1))
    between_sd = math.sqrt(between_var)

    print("=" * 64)
    print("BETA-BINOMIAL EMPIRICAL-BAYES FIT (state random effects)")
    print("=" * 64)
    print(f"states (n>=5 TSDFs)      : {len(df)}")
    print(f"total TSDFs              : {int(n.sum()):,}")
    print(f"total NPL (final) sites  : {int(y.sum()):,}")
    print(f"pooled raw rate          : {y.sum()/n.sum():.5f}")
    print(f"Beta(a,b)                : a={a:.4f}, b={b:.2f}  (kappa={fit['kappa']:.1f})")
    print(f"population listing rate  : {pop_mean:.5f}  (per TSDF, jurisdiction-avg)")
    print(f"between-state SD of rate : {between_sd:.5f}")
    print(f"  -> administrative/jurisdictional component of Var(p), eq. (vardecomp)")
    print(f"log-likelihood           : {fit['loglik']:.2f}")

    post = posterior_summary(df, a, b).sort_values("post_mean", ascending=False)
    post_out = post.reset_index().rename(columns={"index": "State"})
    csv_path = OUT / "state_listing_estimates.csv"
    post_out.to_csv(csv_path, index=False)
    print(f"\nwrote {csv_path}")
    print("\nTop 12 jurisdictions by shrunken listing rate:")
    print(post_out.head(12)[["State", "n_tsdf", "y_npl", "raw_rate", "post_mean", "post_lo", "post_hi"]]
          .to_string(index=False, float_format=lambda v: f"{v:.4f}"))

    # ---- forest plot: raw vs shrunken posterior with 90% CI ----
    top = post.head(20).iloc[::-1]   # plot lowest-to-highest for readability
    yy = np.arange(len(top))
    fig, ax = plt.subplots(figsize=(8, 9))
    ax.hlines(yy, top["post_lo"], top["post_hi"], color="tab:blue", lw=2, alpha=0.6,
              label="90% credible interval (shrunken)")
    ax.plot(top["post_mean"], yy, "o", color="tab:blue", label="posterior mean (shrunken)")
    ax.plot(top["raw_rate"], yy, "x", color="tab:red", label="raw rate $y_s/n_s$")
    ax.axvline(pop_mean, color="gray", ls="--", lw=1, label=f"pooled rate = {pop_mean:.4f}")
    ax.set_yticks(yy); ax.set_yticklabels(top.index)
    ax.set_xlabel("NPL listing intensity per TSDF (state)")
    ax.set_title("Jurisdictional listing rate: empirical-Bayes shrinkage\n"
                 "(prototype; NPL-by-state / TSDF-by-state, see caveats)")
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    png_path = OUT / "state_listing_forest.png"
    fig.savefig(png_path, dpi=130)
    print(f"wrote {png_path}")

    # ---- site-level feature scaffolding (positives) ----
    feats = summarize_hrs_features()
    if not feats.empty:
        fpath = OUT / "hrs_positive_features.csv"
        feats.to_csv(fpath, index=False)
        print(f"\nwrote {fpath}  ({len(feats)} labeled positive sites parsed from HRS extractions)")
        print(feats.to_string(index=False))
    print("\nDONE.")


if __name__ == "__main__":
    main()

# Prototype — jurisdictional listing-rate model

This is a first, runnable proof-of-concept for the chapter *"Estimating the
Listing Probability from Public Records."* It fits the **administrative /
jurisdictional layer** of that model on the real data already in this project,
and scaffolds the site-level technical layer with hooks for later.

It is a prototype, not a validated model. See **Scope & caveats** below.

## What it does

`listing_rate_model.py` fits a **beta-binomial empirical-Bayes random-effects
model** of NPL listing intensity across states:

```
y_s | p_s ~ Binomial(n_s, p_s),     p_s ~ Beta(a, b)
```

for each state `s`, where `n_s` = number of TSDF-type facilities and `y_s` =
number of NPL final-listing sites. It estimates `(a, b)` by maximum marginal
likelihood, reports the population listing rate `a/(a+b)` and the **between-state
spread** of `p_s` (the Beta SD), and produces **empirical-Bayes shrunken**
per-state estimates `Beta(a+y_s, b+n_s-y_s)` with Monte-Carlo 90% credible
intervals.

The between-state variance is a direct estimate of the
**administrative / jurisdictional** term `Var(E[p_i | R_i])` in the report's
variance decomposition (`eq:vardecomp`). The within-state, site-level
**technical** term `E[Var(p_i | R_i)]` is *not* fit here — it needs the
site-level covariate join (RCRAInfo / FRS / hydrogeology), which is the next
step.

## Data sources (all local, real)

- `python/mnt/data/tdfs sites.xlsx` (sheet *Facility Data*) — 25k TSDF-type
  facilities with state and coordinates → the denominators `n_s`.
- `python/Filtered_NPL_Status_Totals.xlsx` — NPL final counts by state → `y_s`.
- `pdfAnalysis/output/*.xlsx` — HRS scoring-document extractions → labeled
  POSITIVE sites and their pathway features (site-level feature scaffolding).

## Run

```bash
cd prototype
python3 listing_rate_model.py
```

Dependencies: `pandas`, `numpy`, `matplotlib` only (no scipy / statsmodels).

## Outputs (written to `prototype/outputs/`)

- `state_listing_estimates.csv` — per-state `n`, `y`, raw rate, shrunken
  posterior mean and 90% interval.
- `state_listing_forest.png` — forest plot of raw vs shrunken rates.
- `hrs_positive_features.csv` — pathway features parsed from the HRS
  extractions (the positives seed for the site-level model).

## Key results (current run)

- 54 jurisdictions, 25,271 TSDFs, 102 NPL final sites; pooled raw rate 0.0040.
- Population listing rate ≈ **0.0048 per TSDF**; **between-state SD ≈ 0.0044** —
  i.e., the jurisdictional spread is about as large as the mean, the empirical
  signature of the administrative-variance term.
- Shrinkage is decisive for small denominators: Delaware (5/30 = 0.167) and
  Puerto Rico (4/63 = 0.063) collapse toward ≈0.02 once sample size is
  accounted for, while high-volume states (e.g., NY, 1037 TSDFs) barely move.
  The raw-ratio "outliers" in the earlier statewise chart are largely
  small-sample artifacts.

## Scope & caveats (important)

- `y_s` counts **NPL final sites by state**, not specifically NPL-listed
  *TSDFs*, and the TSDF denominator is not perfectly contemporaneous with the
  NPL window. The fitted quantity is a **jurisdictional listing intensity**
  proxy that demonstrates the hierarchical machinery — **not** a validated
  per-facility listing probability.
- Only the **jurisdictional** variance component is estimated. The site-level
  technical component requires covariates that are not yet joined.
- The grid-based MLE and Monte-Carlo intervals are adequate for a prototype;
  a production fit would use a proper optimizer / MCMC and a survival model.

## Record linkage to the NPL (step 1)

`record_linkage.py` labels which inventory facilities are also final NPL sites,
producing the per-facility outcome (`listed` = 0/1) that the site-level model
needs in place of the state-count proxy.

- **Sources**: `All TSDF sites` (inventory) and `NPL by date` (the FOIA-004
  *all final NPL sites* list), both sheets of
  `python/mnt/data/TSDF, NPL, and 302_4 Chemicals 401485.xlsx`.
- **Method**: the two sources share no key (the inventory has coordinates and a
  source ID but no EPA handler ID; the NPL list has an EPA ID, address, and city
  but no coordinates), so linkage is **state-blocked fuzzy name matching**
  (`difflib`) corroborated by city, with conservative thresholds. Every match is
  emitted with its score and a confidence class (`high` / `review` / `none`) for
  human review.
- **Outputs** (`prototype/outputs/`): `tsdf_npl_linked.csv` (all facilities with
  the `listed` flag), `tsdf_npl_match_candidates.csv` (high + review rows to
  inspect), `listed_tsdf_by_state.csv`.

### Results (current run)

- 25,276 inventory facilities x 1,340 final NPL sites -> **31 high-confidence
  matches, 14 review candidates, 0.12% facility match rate.**
- The high-confidence matches **skew strongly to federal facilities** (Air Force
  bases, Army ammunition plants and depots, a Marine Corps logistics base) whose
  distinctive names appear verbatim in both lists, plus a few commercial sites
  (e.g., H.O.D. Landfill, Alternate Energy Resources).

### Caveats (read before using the labels)

- **Name/city matching only.** Distinctive names (federal facilities) match
  well; commercial TSDFs with generic names ("... Landfill", "... Recycling")
  are under-matched, so the `listed` flag has both false negatives (conservative
  threshold) and possible false positives. All matches are candidates pending
  review, not verified ground truth.
- **Selection artifact.** That federal facilities dominate the matches is a real
  finding with a caveat for the generator use-case: a commercial waste generator
  does not ship to military bases, so the matched-positives set is not
  representative of the facilities a generator actually chooses among.
- **Broad denominator.** The inventory includes C&D recyclers and inert/MSW
  landfills, not only RCRA Subtitle C hazardous TSDFs.
- **Co-identity, not causation.** The NPL list is final (largely legacy) sites;
  a match means a facility shares an identity with an NPL site, not that an
  operating TSDF caused a listing.
- **No strong key / minor dups.** Production linkage should use FRS Registry IDs
  and/or geocoded coordinates; a few inventory rows are duplicated and many lack
  a city, weakening corroboration.

This partially completes **Next step 1** below: it yields a first per-facility
labeled set, which a verification pass (FRS IDs, coordinates, manual review)
would harden before fitting the site-level model.

## Site-level features (step 2)

`build_features.py` attaches the site-level covariates to the record-linked
dataset and writes a tidy feature matrix.

- **Waste / facility type** (`ft_*`): multi-hot flags parsed from the
  inventory's facility-type text -- POTW, transfer station, landfill (MSW / C&D
  / industrial), recycler, combustor, centralized treatment, hazardous,
  government. This is the "the facilities are not all the same" dimension.
- **Geospatial proxies** computable from coordinates alone: a facility-density
  proxy (`dens_cell`, `dens_3x3` over a 0.2-deg grid) and `dist_nearest_listed_km`.
- **Jurisdiction**: `State`, EPA region.
- **HRS physical layers**: declared as explicit hooks (`hrs_*`, left NaN) with
  sources and status in `feature_manifest.csv` -- depth to groundwater, sole-source
  and principal aquifers (USGS/EPA), distance to surface water (NHD), population
  and wells within the 4-mile target radius (Census / state), soil permeability
  (SSURGO). These need external GIS joins not available offline.

**Outputs**: `site_features.csv` (25,276 facilities x 21 feature columns +
`listed`), `feature_manifest.csv`, `inventory_composition.png`.

### Findings (current run)

- **The inventory is overwhelmingly non-hazardous**: 16,315 POTWs and 4,387
  transfer stations dominate; it is a broad waste-facility list, not the RCRA
  Subtitle C hazardous-TSDF population the risk question is about.
- **The listing signal is concentrated in federal facilities**: listing rate by
  type is 4.4% for `ft_government` (27/612) versus ~0 for every commercial
  category (POTW, landfill, recycler, even `ft_hazardous`). The only feature that
  "predicts" listing in this set is *being a government facility* -- a direct,
  quantified confirmation of the record-linkage selection artifact.

### Why no model is fit here

Given so few positives, dominated by an out-of-scope facility class, on a
non-hazardous denominator, a multivariate classifier would be misleading. This
step therefore stops at feature engineering plus descriptive associations. A
defensible fit requires first: (i) restricting the population to commercial RCRA
Subtitle C TSDFs; (ii) hardening the labels (FRS Registry IDs, coordinates,
review); (iii) populating the HRS physical layers and the per-facility waste
codes with §302.4 / CERCLA-RQ toxicity weights (the `Hax Chemicals` sheet is
available but not yet joined). Only then do the frailty / penalized fits in the
report chapter become honest.

## Next steps (hooks already in place)

1. **Record linkage** — join the TSDF inventory (has lat/long) to FRS and the
   NPL/SEMS inventory to label *which TSDFs* listed, replacing the state-count
   proxy with true per-facility outcomes.
2. **Site-level covariates** — attach HRS pathway features (positives already
   parsed here), RCRAInfo/ECHO compliance history, and geospatial layers
   (aquifers, depth-to-water, population/wells within radius).
3. **Hierarchical survival model** — replace the binomial snapshot with the
   frailty Cox model `eq:hazard`, fitting fixed-effect risk drivers (the
   "problem-site parameters") and the state random effect jointly.
4. **Calibration & temporal validation** — back-test against documented PRP
   outcomes, per the report's QA step.

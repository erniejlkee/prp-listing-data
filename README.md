# Data and code for "Liable Without Control"

Supplementary data and analysis code for:

> Kee, E., Miller, K., & Choi, H. *Liable Without Control: A Risk-Economic
> Framework for Managing a Waste Generator's Superfund Liability under
> Listing Uncertainty.* Submitted to *Reliability Engineering & System
> Safety* (2026).

Archived release: **DOI:
[10.5281/zenodo.21502158](https://doi.org/10.5281/zenodo.21502158)**
(concept DOI — always resolves to the latest version).

All data derive from publicly available U.S. Environmental Protection
Agency (EPA) sources. No new data were collected and no confidential
information is included.

## Contents

```
code/       Analysis scripts for the illustrative prototype (Section:
            "Estimating the Listing Probability from Public Records")
data/
  source/   Public EPA-derived input tables (retrieved Oct 2024 - May 2026)
  derived/  Outputs produced by the scripts in code/
figures/    Figures produced by the scripts
docs/       DATA_DICTIONARY.md (field-level documentation) and
            PROTOTYPE_NOTES.md (detailed methods, results, and caveats)
```

## Data provenance

| File (data/source/) | Origin |
|---|---|
| tdfs sites.xlsx | EPA/OLEM waste-facility inventory (2020) via U.S. DOI National Atlas compilation; ~25k TSDF-type facilities with coordinates |
| TSDF, NPL, and 302_4 Chemicals 401485.xlsx | Consolidated workbook: TSDF inventory; final NPL sites (EPA FOIA-004 "all final NPL sites"); CERCLA §302.4 hazardous-substance list |
| Filtered_NPL_Status_Totals.xlsx | NPL final-site counts by state, from the EPA NPL "sites by listing date" listing |
| Table_302_4_Hazardous_Substances.xlsx | 40 CFR §302.4 hazardous substances and reportable quantities |

Retrieval dates and processing steps are documented in
`docs/PROTOTYPE_NOTES.md`.

## Reproducing the analysis

Dependencies: Python 3, `pandas`, `numpy`, `matplotlib`, `openpyxl`.

The scripts were written against the original project layout and read the
Excel inputs by relative path; to run them here, adjust the input paths at
the top of each script to point to `data/source/` (a comment marks each
path). Run order:

1. `code/record_linkage.py` — links the TSDF inventory to final NPL sites
   (state-blocked fuzzy name matching) → `tsdf_npl_linked.csv`
2. `code/build_features.py` — site-level feature matrix →
   `site_features.csv`, `feature_manifest.csv`
3. `code/listing_rate_model.py` — beta-binomial empirical-Bayes model of
   state listing intensity → `state_listing_estimates.csv`, forest plot

## Important caveats

This is an illustrative prototype, not a validated model. The record
linkage is name/city-based and conservative; the `listed` labels are
candidates, not verified ground truth; and the facility inventory is
broader than RCRA Subtitle C hazardous-waste TSDFs. See
`docs/PROTOTYPE_NOTES.md` for the full discussion — these caveats mirror
the paper's conclusion that data quality, not method, is the binding
constraint.

## Licenses

- Code (`code/`): MIT License (see `LICENSE`)
- Data and documentation (`data/`, `docs/`, `figures/`): CC BY 4.0 (see
  `LICENSE-DATA`). Underlying EPA source data are U.S. government works
  in the public domain.

## Contact

Ernie Kee — erniekee@illinois.edu

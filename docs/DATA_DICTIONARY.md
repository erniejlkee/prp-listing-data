# Data dictionary — derived datasets

All files in `data/derived/`, produced by the scripts in `code/`.

## tsdf_npl_linked.csv (25,276 rows)

One row per inventory facility, with the NPL record-linkage result.

| Field | Description |
|---|---|
| Name, City, State | Facility identity from the inventory |
| Latitude, Longitude | Facility coordinates (decimal degrees) |
| Facility Type (Source) | Free-text facility type with inventory source attribution |
| score | Fuzzy name-match score vs. best NPL candidate (0–1, difflib ratio) |
| npl_name, epa_id, npl_city | Matched final-NPL site, EPA site ID, and its city (blank if none) |
| city_match | True if inventory and NPL city agree |
| match_class | `high` / `review` / `none` — match confidence class |
| listed | 1 if match_class is `high`, else 0 (candidate label, not verified) |

## tsdf_npl_match_candidates.csv (45 rows)

Subset of the above: the 31 `high` and 14 `review` rows, for human review.
Same fields.

## site_features.csv (25,276 rows)

Feature matrix for the site-level model. Identity fields as above, plus:

| Field | Description |
|---|---|
| listed | Outcome label from record linkage (see caveats) |
| ft_potw … ft_government | Multi-hot facility-type flags parsed from inventory text (POTW, transfer, landfill MSW/C&D/industrial, recycler, combustor, centralized treatment, hazardous, government) |
| dens_cell, dens_3x3 | Facility-density proxies on a 0.2° grid (own cell; 3×3 neighborhood) |
| dist_nearest_listed_km | Great-circle distance to nearest listed facility |
| hrs_depth_to_water_m, hrs_sole_source_aquifer, hrs_principal_aquifer, hrs_dist_surface_water_km, hrs_pop_within_4mi, hrs_wells_within_4mi, hrs_soil_permeability | HRS physical-pathway covariates — declared hooks, all NaN (require external GIS joins; see feature_manifest.csv) |

## feature_manifest.csv

One row per feature domain: feature name(s), source, and status
(`POPULATED` or hook/NaN with the external source needed).

## state_listing_estimates.csv (54 rows)

Beta-binomial empirical-Bayes estimates per jurisdiction.

| Field | Description |
|---|---|
| State | Two-letter jurisdiction code (incl. DC, PR, territories) |
| n_tsdf | TSDF-type facilities in inventory (denominator) |
| y_npl | Final NPL sites in state (numerator; state-count proxy, not TSDF-specific) |
| raw_rate | y_npl / n_tsdf |
| post_mean | Empirical-Bayes shrunken posterior mean of the listing rate |
| post_lo, post_hi | Monte-Carlo 90% credible interval |

## listed_tsdf_by_state.csv

Count of high-confidence linked (listed) facilities by state.

## hrs_positive_features.csv

Pathway flags (groundwater / surface water / soil / air) parsed from HRS
scoring-document extractions for NPL-listed sites; `tables` is the number
of tables parsed from the scoring document.

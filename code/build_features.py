#!/usr/bin/env python3
"""
Prototype step 2: site-level feature matrix.

Attaches to the record-linked dataset (`outputs/tsdf_npl_linked.csv`):
  (a) WASTE / FACILITY-TYPE features parsed from the inventory's facility-type
      text -- the "waste types handled" the facilities are not all the same;
  (b) GEOSPATIAL proxies computable from coordinates alone -- a facility-density
      proxy and distance to the nearest listed facility;
  (c) STATE / EPA region for the jurisdictional random effect;
and writes a tidy `site_features.csv` with the `listed` outcome.

The genuine HRS physical layers (aquifer vulnerability, depth to groundwater,
distance to surface water, population/wells within the target-distance radius,
soil permeability) require external GIS datasets and are NOT populated here;
they are declared as explicit hooks in `attach_hrs_physical_layers` and listed,
with sources and status, in `outputs/feature_manifest.csv`.

This step deliberately stops at FEATURE ENGINEERING plus descriptive
associations. It does NOT fit a multivariate classifier: the positive set is
tiny and dominated by federal facilities (see record-linkage caveats), so a
fitted model would be misleading until the labels are hardened and de-skewed.

Dependencies: pandas, numpy, matplotlib (stdlib re, math).
"""
from __future__ import annotations
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
LINKED = OUT / "tsdf_npl_linked.csv"

# facility/waste-type keyword -> feature flag (matched against the source text)
FTYPE = {
    "ft_potw":              r"Owned Treatment Works",
    "ft_transfer":          r"Transfer Station",
    "ft_landfill":          r"Landfill",
    "ft_landfill_msw":      r"Municipal Solid Waste Landfill",
    "ft_landfill_cd":       r"Construction and Demolition Landfill|Inert",
    "ft_landfill_indust":   r"Industrial Waste Landfill",
    "ft_recycler":          r"Recycler",
    "ft_combustor":         r"Combustion|Incinerat|Boiler|Arc Furnace|Autoclave",
    "ft_treatment_central": r"Centralized Waste Treatment",
    "ft_hazardous":         r"Hazardous",
    "ft_government":        r"Government-Owned|Federally Owned|Federal",
}

EARTH_KM = 6371.0


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    d = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_KM * np.arcsin(np.sqrt(d))


def facility_type_features(df: pd.DataFrame) -> pd.DataFrame:
    txt = df["Facility Type (Source)"].fillna("").astype(str)
    for col, pat in FTYPE.items():
        df[col] = txt.str.contains(pat, case=False, regex=True).astype(int)
    return df


def grid_density(df: pd.DataFrame, cell: float = 0.2) -> pd.DataFrame:
    """Coordinate-only density proxy: counts in the facility's 0.2-deg cell and
    its 3x3 neighborhood (a crude industrialization / co-location proxy)."""
    from collections import Counter
    lat = df["Latitude"].values
    lon = df["Longitude"].values
    cells = []
    for la, lo in zip(lat, lon):
        if la != la or lo != lo:           # NaN check
            cells.append(None)
        else:
            cells.append((math.floor(la / cell), math.floor(lo / cell)))
    cnt = Counter(c for c in cells if c is not None)
    local, nbr = [], []
    for c in cells:
        if c is None:
            local.append(np.nan); nbr.append(np.nan); continue
        i, j = c
        local.append(cnt.get((i, j), 0))
        nbr.append(sum(cnt.get((i + di, j + dj), 0)
                       for di in (-1, 0, 1) for dj in (-1, 0, 1)))
    df["dens_cell"] = local
    df["dens_3x3"] = nbr
    return df


def dist_to_nearest_listed(df: pd.DataFrame) -> pd.DataFrame:
    pos = df[df["listed"] == 1].dropna(subset=["Latitude", "Longitude"])
    plat, plon = pos["Latitude"].values, pos["Longitude"].values
    out = np.full(len(df), np.nan)
    lat = df["Latitude"].values
    lon = df["Longitude"].values
    for k in range(len(df)):
        if np.isnan(lat[k]):
            continue
        d = haversine_km(lat[k], lon[k], plat, plon)
        d = d[d > 0.01]  # exclude self / co-located duplicate
        out[k] = d.min() if len(d) else np.nan
    df["dist_nearest_listed_km"] = out
    return df


def attach_hrs_physical_layers(df: pd.DataFrame) -> pd.DataFrame:
    """HOOK (not populated). Each column below requires an external GIS join on
    the facility coordinates; left as NaN until those layers are obtained.

        hrs_depth_to_water_m      USGS / state well logs
        hrs_sole_source_aquifer   EPA sole-source aquifer polygons
        hrs_principal_aquifer     USGS principal aquifers
        hrs_dist_surface_water_km USGS National Hydrography Dataset
        hrs_pop_within_4mi        US Census blocks (HRS target-distance radius)
        hrs_wells_within_4mi      state water-well databases
        hrs_soil_permeability     NRCS SSURGO
    """
    for c in ["hrs_depth_to_water_m", "hrs_sole_source_aquifer", "hrs_principal_aquifer",
              "hrs_dist_surface_water_km", "hrs_pop_within_4mi", "hrs_wells_within_4mi",
              "hrs_soil_permeability"]:
        df[c] = np.nan
    return df


def write_manifest():
    rows = [
        ("facility/waste type", "ft_*", "inventory facility-type text", "POPULATED"),
        ("geospatial proxy", "dens_cell, dens_3x3", "facility coordinates (this script)", "POPULATED"),
        ("geospatial proxy", "dist_nearest_listed_km", "facility coordinates + linked labels", "POPULATED"),
        ("jurisdiction", "State, EPA Region", "inventory", "POPULATED"),
        ("HRS groundwater", "hrs_depth_to_water_m", "USGS / state well logs", "HOOK"),
        ("HRS groundwater", "hrs_sole_source_aquifer", "EPA sole-source aquifer polygons", "HOOK"),
        ("HRS groundwater", "hrs_principal_aquifer", "USGS principal aquifers", "HOOK"),
        ("HRS surface water", "hrs_dist_surface_water_km", "USGS NHD", "HOOK"),
        ("HRS population target", "hrs_pop_within_4mi", "US Census blocks", "HOOK"),
        ("HRS drinking water", "hrs_wells_within_4mi", "state well databases", "HOOK"),
        ("HRS soil", "hrs_soil_permeability", "NRCS SSURGO", "HOOK"),
        ("waste toxicity weight", "tau (per waste code)", "Hax Chemicals / §302.4 (CERCLA RQ)", "AVAILABLE, not yet joined"),
    ]
    m = pd.DataFrame(rows, columns=["domain", "feature", "source", "status"])
    m.to_csv(OUT / "feature_manifest.csv", index=False)
    return m


def main():
    if not LINKED.exists():
        raise SystemExit("Run record_linkage.py first (need outputs/tsdf_npl_linked.csv).")
    df = pd.read_csv(LINKED)
    df = facility_type_features(df)
    df = grid_density(df)
    df = dist_to_nearest_listed(df)
    df = attach_hrs_physical_layers(df)

    feat_cols = (["Name", "City", "State", "Latitude", "Longitude", "listed"]
                 + list(FTYPE) + ["dens_cell", "dens_3x3", "dist_nearest_listed_km"]
                 + [c for c in df.columns if c.startswith("hrs_")])
    site = df[feat_cols]
    site.to_csv(OUT / "site_features.csv", index=False)
    manifest = write_manifest()

    print("=" * 66)
    print("SITE-LEVEL FEATURE MATRIX")
    print("=" * 66)
    print(f"facilities                : {len(site):,}")
    print(f"listed (high-confidence)  : {int(site['listed'].sum())}")
    print(f"feature columns written   : {len(feat_cols)-6} "
          f"({sum(1 for r in manifest['status'] if r=='POPULATED')} populated groups, "
          f"{sum(1 for r in manifest['status'] if r=='HOOK')} HRS hooks)")

    # --- inventory composition: this is mostly NON-hazardous facilities ---
    comp = {k: int(df[k].sum()) for k in FTYPE}
    print("\nInventory composition (facility-type flags, multi-label):")
    for k, v in sorted(comp.items(), key=lambda kv: -kv[1]):
        print(f"  {v:6d}  {k}")
    print("  NOTE: dominated by POTWs and transfer stations -- a broad waste-facility")
    print("        list, NOT the RCRA Subtitle C hazardous-TSDF population of interest.")

    # --- descriptive associations only (NOT a fitted model) ---
    print("\nListing rate by facility-type flag (descriptive; tiny, federal-skewed positives):")
    print(f"{'flag':22s} {'n':>7s} {'listed':>7s} {'rate':>9s}")
    for k in FTYPE:
        sub = df[df[k] == 1]
        n = len(sub); m = int(sub["listed"].sum())
        print(f"{k:22s} {n:7d} {m:7d} {(m/n if n else 0):9.4f}")

    print("\nGeospatial proxy, listed vs not (mean):")
    for col in ["dens_3x3", "dist_nearest_listed_km"]:
        g = df.groupby("listed")[col].mean()
        print(f"  {col:24s} not-listed={g.get(0, float('nan')):.2f}  listed={g.get(1, float('nan')):.2f}")

    # --- composition bar chart ---
    fig, ax = plt.subplots(figsize=(8, 4.5))
    items = sorted(comp.items(), key=lambda kv: kv[1])
    ax.barh([k[3:] for k, _ in items], [v for _, v in items], color="tab:gray")
    ax.set_xscale("log")
    ax.set_xlabel("facilities (log scale, multi-label)")
    ax.set_title("Inventory composition by facility/waste type\n"
                 "(mostly non-hazardous: POTWs, transfer stations, MSW/C&D)")
    fig.tight_layout()
    fig.savefig(OUT / "inventory_composition.png", dpi=130)
    print(f"\nwrote {OUT/'site_features.csv'}")
    print(f"wrote {OUT/'feature_manifest.csv'}")
    print(f"wrote {OUT/'inventory_composition.png'}")
    print("\nDONE. (feature engineering + descriptive only; no classifier fit -- see header)")


if __name__ == "__main__":
    main()

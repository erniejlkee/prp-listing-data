#!/usr/bin/env python3
"""
Prototype: record linkage of the TSDF inventory to the final NPL site list.

Goal: label which individual facilities in the TSDF inventory are also NPL
(Superfund) sites, producing a per-facility outcome (listed = 0/1) to replace
the state-count proxy used in `listing_rate_model.py`.

Method (honest about its limits):
  * The two sources share no common key -- the inventory carries a source ID and
    coordinates but not the EPA handler ID, and the NPL list carries an EPA ID,
    address, and city but no coordinates.  So linkage is by **state-blocked
    fuzzy name matching**, corroborated by city, using only the standard library
    (difflib).  This is deterministic and transparent, not a trained matcher.
  * The NPL list is "all FINAL NPL sites" -- predominantly contaminated/closed
    sites, many of which are NOT current operating TSDFs.  A match therefore
    means "a facility in the inventory shares an identity with an NPL site,"
    and the match RATE is itself an informative (low) number.  All matches are
    emitted with scores and a confidence class for human review; none should be
    treated as ground truth without it.

Dependencies: pandas, numpy (difflib is stdlib).
"""
from __future__ import annotations
import io
import re
import difflib
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(exist_ok=True)

COMBINED = BASE / "python" / "mnt" / "data" / "TSDF, NPL, and 302_4 Chemicals 401485.xlsx"

LEGAL = {"INC", "INCORPORATED", "LLC", "LLP", "LP", "CO", "CORP", "CORPORATION",
         "COMPANY", "LTD", "THE", "USA", "US"}
BIDI = dict.fromkeys(map(ord, "‪‫‬‭‮‎‏"), None)

HIGH = 0.90   # name ratio for a high-confidence match (with city)
SURE = 0.95   # name ratio that is high-confidence even without city agreement
REVIEW = 0.85  # name ratio worth a manual look


def clean(s) -> str:
    if not isinstance(s, str):
        return ""
    s = s.translate(BIDI)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().upper()


def name_key(name: str) -> str:
    """Normalized name with legal suffixes removed, for matching."""
    n = re.sub(r"[^A-Z0-9 ]", " ", clean(name))
    toks = [t for t in n.split() if t not in LEGAL]
    return " ".join(toks).strip()


def read_combined(sheet, header=0, **kw):
    with open(COMBINED, "rb") as f:
        b = f.read()
    return pd.read_excel(io.BytesIO(b), sheet_name=sheet, header=header, **kw)


def load_tsdf() -> pd.DataFrame:
    df = read_combined("All TSDF sites")
    df = df.rename(columns={c: c.strip() for c in df.columns})
    df = df.dropna(subset=["Name", "State"]).copy()
    df["State"] = df["State"].map(clean)
    df["City_n"] = df["City"].map(clean)
    df["key"] = df["Name"].map(name_key)
    df = df[df["key"].str.len() > 0]
    return df.reset_index(drop=True)


def load_npl() -> pd.DataFrame:
    raw = read_combined("NPL by date", header=None)
    # find the header row that contains 'Site Name'
    hdr = None
    for i in range(min(12, len(raw))):
        rowvals = [clean(v) for v in raw.iloc[i].tolist()]
        if any(v.startswith("SITE NAME") for v in rowvals):
            hdr = i
            break
    cols = [clean(v) for v in raw.iloc[hdr].tolist()]
    df = raw.iloc[hdr + 1:].copy()
    df.columns = cols
    # keep the columns we recognize
    keep = {c: c for c in df.columns if c in
            ("REGION", "STATE", "SITE NAME", "SITE ID", "EPA ID", "ADDRESS", "CITY", "ZIP", "COUNTY")}
    df = df.rename(columns=keep)
    df = df[[c for c in ("STATE", "SITE NAME", "EPA ID", "CITY", "COUNTY") if c in df.columns]].copy()
    df = df.dropna(subset=["SITE NAME", "STATE"])
    df["STATE"] = df["STATE"].map(clean)
    df["CITY_n"] = df.get("CITY", "").map(clean) if "CITY" in df.columns else ""
    df["key"] = df["SITE NAME"].map(name_key)
    df = df[(df["key"].str.len() > 0) & (df["STATE"].str.len() == 2)]
    return df.reset_index(drop=True)


def link(tsdf: pd.DataFrame, npl: pd.DataFrame) -> pd.DataFrame:
    rows = []
    npl_by_state = {st: g for st, g in npl.groupby("STATE")}
    for r in tsdf.itertuples(index=False):
        cand = npl_by_state.get(r.State)
        best = dict(score=0.0, npl_name="", epa_id="", npl_city="", city_match=False)
        if cand is not None and len(cand):
            keys = cand["key"].tolist()
            m = difflib.get_close_matches(r.key, keys, n=1, cutoff=REVIEW)
            if m:
                j = keys.index(m[0])
                row = cand.iloc[j]
                score = difflib.SequenceMatcher(None, r.key, m[0]).ratio()
                city_match = bool(r.City_n) and (r.City_n == clean(row.get("CITY", "")))
                best = dict(score=round(score, 4),
                            npl_name=row["SITE NAME"], epa_id=row.get("EPA ID", ""),
                            npl_city=clean(row.get("CITY", "")), city_match=city_match)
        rows.append(best)
    res = pd.DataFrame(rows)
    out = pd.concat([tsdf[["Name", "City", "State", "Latitude", "Longitude",
                           "Facility Type (Source)"]].reset_index(drop=True), res], axis=1)

    def classify(s, cm):
        if s >= SURE or (s >= HIGH and cm):
            return "high"
        if s >= REVIEW:
            return "review"
        return "none"
    out["match_class"] = [classify(s, cm) for s, cm in zip(out["score"], out["city_match"])]
    out["listed"] = (out["match_class"] == "high").astype(int)
    return out


def main():
    tsdf = load_tsdf()
    npl = load_npl()
    print("=" * 66)
    print("RECORD LINKAGE: TSDF inventory  x  final NPL site list")
    print("=" * 66)
    print(f"TSDF inventory facilities : {len(tsdf):,}")
    print(f"NPL final sites (parsed)  : {len(npl):,}")

    linked = link(tsdf, npl)
    counts = linked["match_class"].value_counts()
    n_high = int(counts.get("high", 0))
    n_rev = int(counts.get("review", 0))
    print(f"\nhigh-confidence matches   : {n_high}")
    print(f"needs-review candidates   : {n_rev}")
    print(f"facility match rate (high): {n_high/len(tsdf):.4%}")

    full = OUT / "tsdf_npl_linked.csv"
    linked.to_csv(full, index=False)
    print(f"\nwrote {full}  (all facilities; 'listed' = high-confidence flag)")

    review = linked[linked["match_class"].isin(["high", "review"])].sort_values(
        ["match_class", "score"], ascending=[True, False])
    rpath = OUT / "tsdf_npl_match_candidates.csv"
    review.to_csv(rpath, index=False)
    print(f"wrote {rpath}  ({len(review)} candidates for human review)")

    print("\nSample high-confidence matches:")
    cols = ["Name", "City", "State", "npl_name", "npl_city", "score", "city_match"]
    print(linked[linked.match_class == "high"][cols].head(15).to_string(index=False))

    # per-state positive counts from the linkage (compare to state-proxy model)
    by_state = (linked[linked.listed == 1].groupby("State").size()
                .rename("listed_tsdf").sort_values(ascending=False))
    spath = OUT / "listed_tsdf_by_state.csv"
    by_state.to_csv(spath)
    print(f"\nwrote {spath}")
    print("Top states by linked listed-TSDF count:")
    print(by_state.head(10).to_string())
    print("\nNOTE: matches are name/city-based candidates, not verified ground truth.")
    print("DONE.")


if __name__ == "__main__":
    main()

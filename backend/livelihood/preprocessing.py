"""Data validation and cleaning. Raw data is never modified; a cleaned copy plus a report is returned.

Rules (each one is counted in the report):
- Columns that look like personal identifiers are dropped (config.PII_PATTERNS).
- Data from different sources (e.g. SYNTHETIC_DEMO and PLFS) must never be mixed in one run.
- Exact duplicate rows are removed; then duplicate household_id keeps the first record.
- Impossible values become missing (not guessed): negative land, months outside 0-12,
  income shares outside 0-1, unknown category codes.
- A household must have at least one activity, or it is excluded (it carries no livelihood signal).
- Missing values are reported per column, never filled in here. Features decide how to treat them.
- Outliers are flagged (Tukey IQR rule), not removed.
"""
import numpy as np
import pandas as pd

from .config import ACTIVITY_IDS, EDUCATION_LEVELS, PII_PATTERNS


class MixedSourceError(ValueError):
    pass


def drop_pii(df):
    pii = [c for c in df.columns if any(p in c.lower() for p in PII_PATTERNS)]
    return df.drop(columns=pii), pii


def validate(raw: pd.DataFrame, allow_mixed_sources=False):
    rep = {"rows_in": int(len(raw)), "columns_in": int(raw.shape[1])}
    df = raw.copy()
    df, pii = drop_pii(df)
    rep["pii_columns_dropped"] = pii

    if "data_source" not in df.columns:
        raise ValueError("data_source column is required so synthetic and real data are never confused")
    sources = sorted(df.data_source.dropna().unique().tolist())
    rep["data_sources"] = sources
    if len(sources) > 1 and not allow_mixed_sources:
        raise MixedSourceError(f"Refusing to mix data sources in one run: {sources}")

    n0 = len(df)
    df = df.drop_duplicates()
    rep["exact_duplicate_rows_removed"] = int(n0 - len(df))
    n1 = len(df)
    df = df.drop_duplicates("household_id", keep="first")
    rep["duplicate_household_ids_removed"] = int(n1 - len(df))

    fixes = {}
    if "land_owned_acres" in df:
        bad = df.land_owned_acres < 0
        fixes["negative_land_set_missing"] = int(bad.sum())
        df.loc[bad, "land_owned_acres"] = np.nan
    bad_months = 0
    for a in ACTIVITY_IDS:
        c = f"months_{a}"
        if c in df:
            b = (df[c] < 0) | (df[c] > 12)
            bad_months += int(b.sum())
            df.loc[b, c] = np.nan
        s = f"income_share_{a}"
        if s in df:
            b = (df[s] < 0) | (df[s] > 1)
            df.loc[b, s] = np.nan
    fixes["months_out_of_range_set_missing"] = bad_months
    valid_occ = set(ACTIVITY_IDS)
    bad = ~df.primary_occupation.isin(valid_occ) & df.primary_occupation.notna()
    fixes["unknown_primary_occupation_set_missing"] = int(bad.sum())
    df.loc[bad, "primary_occupation"] = np.nan
    for col in ("head_education", "highest_education_in_household"):
        if col in df:
            b = ~df[col].isin(EDUCATION_LEVELS) & df[col].notna()
            df.loc[b, col] = np.nan
    rep["value_fixes"] = fixes

    act = df[[f"act_{a}" for a in ACTIVITY_IDS]].fillna(0).astype(int)
    df[[f"act_{a}" for a in ACTIVITY_IDS]] = act
    none = act.sum(axis=1) == 0
    rep["households_without_any_activity_excluded"] = int(none.sum())
    df = df[~none].copy()

    # Primary occupation that the household does not list as an activity = inconsistent record.
    occ_listed = [bool(o in ACTIVITY_IDS and r[f"act_{o}"] == 1) if isinstance(o, str) else True
                  for o, (_, r) in zip(df.primary_occupation, df.iterrows())]
    rep["primary_occupation_not_in_activity_list"] = int((~np.array(occ_listed)).sum())

    rep["missing_by_column"] = {c: int(v) for c, v in df.isna().sum().items() if v > 0}
    rep["rows_out"] = int(len(df))
    df["n_activities"] = act.loc[df.index].sum(axis=1)
    rep["outliers"] = outlier_flags(df)
    return df.reset_index(drop=True), rep


def outlier_flags(df):
    out = {}
    for col in ("land_owned_acres", "household_size", "n_activities", "mgnrega_days_last_year"):
        if col not in df:
            continue
        x = df[col].dropna()
        if col in ("land_owned_acres", "mgnrega_days_last_year"):
            x = x[x > 0]          # zero-inflated: fences are computed among households that have any
        q1, q3 = x.quantile([.25, .75])
        hi = q3 + 1.5 * (q3 - q1)
        lo = q1 - 1.5 * (q3 - q1)
        out[col] = {"lower_fence": float(lo), "upper_fence": float(hi),
                    "n_flagged": int(((x > hi) | (x < lo)).sum())}
    return out

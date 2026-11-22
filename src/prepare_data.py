"""Step 1: clean Census PCA-SC district files into one table of rural sub-district units.

Unit of analysis = the rural Scheduled Caste population of one sub-district (tehsil / CD block).
Output: data/processed/units.csv (activity mix + context indicators) and reports/data_quality.json.
"""
import json

import numpy as np
import pandas as pd

from config import ACTIVITY_COLS, BROAD, MIN_SC_HOUSEHOLDS, PROCESSED, RAW, REPORTS, STATE_NAMES

CODE_COLS = ["State", "District", "Subdistt"]


def load_raw():
    frames = []
    for f in sorted(RAW.glob("PC11_PCA-SCST-SC-*.xlsx")):
        df = pd.read_excel(f, dtype={c: str for c in CODE_COLS + ["Town/Village", "Ward", "EB"]})
        df["source_file"] = f.name
        frames.append(df)
    if not frames:
        raise SystemExit("No raw files in data/raw. Run: python src/download_data.py")
    return pd.concat(frames, ignore_index=True)


def quality_checks(df):
    """Internal-consistency checks the Census tables should satisfy."""
    checks = {
        "male + female = persons": (df.TOT_M + df.TOT_F != df.TOT_P),
        "main + marginal = total workers": (df.MAINWORK_P + df.MARGWORK_P != df.TOT_WORK_P),
        "workers + non-workers = population": (df.TOT_WORK_P + df.NON_WORK_P != df.TOT_P),
        "4 main categories = main workers": (
            df[["MAIN_CL_P", "MAIN_AL_P", "MAIN_HH_P", "MAIN_OT_P"]].sum(axis=1) != df.MAINWORK_P),
        "4 marginal categories = marginal workers": (
            df[["MARG_CL_P", "MARG_AL_P", "MARG_HH_P", "MARG_OT_P"]].sum(axis=1) != df.MARGWORK_P),
        "literate + illiterate = population": (df.P_LIT + df.P_ILL != df.TOT_P),
        "literates <= population aged 7+": (df.P_LIT > df.TOT_P - df.P_06),
    }
    return {k: int(v.sum()) for k, v in checks.items()}


def build():
    raw = load_raw()
    rows_raw = len(raw)
    num_cols = raw.columns[9:-1]
    missing = int(raw[num_cols].isna().sum().sum())
    raw[num_cols] = raw[num_cols].apply(pd.to_numeric, errors="coerce")

    sub = raw[(raw.Level == "SUB-DISTRICT") & (raw.TRU == "Rural")].copy()
    sub = sub.rename(columns={"No_HH_Head": "sc_households"})
    dup = int(sub.duplicated(CODE_COLS).sum())
    sub = sub.drop_duplicates(CODE_COLS)
    qc = quality_checks(sub)

    n_rural = len(sub)
    no_sc = int((sub.sc_households == 0).sum())
    small = int(((sub.sc_households > 0) & (sub.sc_households < MIN_SC_HOUSEHOLDS)).sum())
    sub = sub[sub.sc_households >= MIN_SC_HOUSEHOLDS].copy()
    sub = sub[sub.TOT_WORK_P > 0].copy()

    w = sub.TOT_WORK_P
    out = pd.DataFrame({
        # Anonymous unit id; place names are public geography but kept out of the app.
        "unit_id": [f"U{i:04d}" for i in range(len(sub))],
        "state_code": sub.State.values,
        "state": sub.State.map(STATE_NAMES).values,
        "district_code": sub.District.values,
        "subdistrict_code": sub.Subdistt.values,
        "subdistrict_name": sub.Name.str.strip().values,
        "sc_households": sub.sc_households.values,
        "sc_population": sub.TOT_P.values,
        "sc_workers": w.values,
    })
    pairs = {
        "main_cultivation": "MAIN_CL_P", "main_farm_labour": "MAIN_AL_P",
        "main_household_industry": "MAIN_HH_P", "main_other_work": "MAIN_OT_P",
        "seasonal_cultivation": "MARG_CL_P", "seasonal_farm_labour": "MARG_AL_P",
        "seasonal_household_industry": "MARG_HH_P", "seasonal_other_work": "MARG_OT_P",
    }
    for new, old in pairs.items():
        out[new] = (sub[old] / w).values
    # Renormalise so each unit's mix sums to exactly 1 (fixes tiny count inconsistencies).
    s = out[ACTIVITY_COLS].sum(axis=1)
    out[ACTIVITY_COLS] = out[ACTIVITY_COLS].div(s, axis=0)

    pop7 = (sub.TOT_P - sub.P_06).values
    pop7_f = (sub.TOT_F - sub.F_06).values
    out["literacy_rate"] = sub.P_LIT.values / pop7
    out["female_literacy_rate"] = sub.F_LIT.values / np.where(pop7_f > 0, pop7_f, np.nan)
    out["work_participation"] = w.values / sub.TOT_P.values
    out["female_work_participation"] = sub.TOT_WORK_F.values / sub.TOT_F.values
    out["female_share_of_workers"] = sub.TOT_WORK_F.values / w.values
    out["seasonal_share"] = sub.MARGWORK_P.values / w.values
    out["short_seasonal_share"] = sub.MARGWORK_0_3_P.values / w.values  # worked < 3 months
    for name, cols in BROAD.items():
        out["broad_" + name.lower().replace(" ", "_")] = out[cols].sum(axis=1)
    # Number of broad activities that each employ >= 10% of workers: a simple diversity count.
    broad = out[[c for c in out.columns if c.startswith("broad_")]]
    out["n_activities_10pct"] = (broad >= 0.10).sum(axis=1)
    p = broad.clip(lower=1e-12)
    out["diversity_index"] = -(p * np.log(p)).sum(axis=1) / np.log(4)  # 0 = one activity, 1 = even mix

    PROCESSED.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    out.to_csv(PROCESSED / "units.csv", index=False)

    report = {
        "raw_rows_all_levels": rows_raw,
        "district_files": int(raw.source_file.nunique()),
        "missing_numeric_cells": missing,
        "rural_subdistrict_rows": n_rural,
        "duplicate_rows_removed": dup,
        "dropped_no_sc_households": no_sc,
        f"dropped_under_{MIN_SC_HOUSEHOLDS}_sc_households": small,
        "units_kept": len(out),
        "sc_households_covered": int(out.sc_households.sum()),
        "sc_population_covered": int(out.sc_population.sum()),
        "units_by_state": out.state.value_counts().to_dict(),
        "consistency_check_failures": qc,
        "units_with_single_dominant_activity_(>=70%)": int((broad.max(axis=1) >= 0.7).sum()),
        "median_n_activities_10pct": float(out.n_activities_10pct.median()),
    }
    (REPORTS / "data_quality.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    return out


if __name__ == "__main__":
    build()

"""Multi-activity livelihood representations.

Main representation ("effort share"): for each household, the share of its livelihood that comes
from each activity. Income shares are used when the household reported income; otherwise the
share of working months. The basis is recorded per household (share_basis), so nothing is hidden.
Shares sum to 1. They are square-root (Hellinger) transformed, so Euclidean distance between
households equals the Hellinger distance between their activity mixes.

Alternative representations exist for model comparison and stability tests:
  binary          multi-hot activity set (Jaccard distance)
  raw_share       shares without the square-root transform
  months_share    months basis for everyone (ignores income)
  threshold5      activities under 5% of a household's effort dropped, then renormalised
  mixed           activities + context (land, education, household size, migration) for Gower / k-prototypes
"""
import numpy as np
import pandas as pd

from .config import ACTIVITY_IDS, EDUCATION_LEVELS

ACT_COLS = [f"act_{a}" for a in ACTIVITY_IDS]


def binary_matrix(df):
    return df[ACT_COLS].to_numpy(dtype=float)


def months_share(df):
    m = df[[f"months_{a}" for a in ACTIVITY_IDS]].to_numpy(dtype=float)
    b = binary_matrix(df)
    # Missing months for a listed activity: use 1 month (the minimum that is certainly true).
    m = np.where(np.isnan(m), b * 1.0, m) * b
    m = np.where(m.sum(1, keepdims=True) == 0, b, m)
    return m / m.sum(1, keepdims=True)


def effort_share(df):
    inc = df[[f"income_share_{a}" for a in ACTIVITY_IDS]].to_numpy(dtype=float)
    ms = months_share(df)
    b = binary_matrix(df)
    usable = (~np.isnan(inc).any(1)) & (np.nansum(inc, 1) > 0.95) & (np.nansum(inc, 1) < 1.05)
    inc = np.where(np.isnan(inc), 0, inc) * b
    inc_n = inc / np.where(inc.sum(1, keepdims=True) == 0, 1, inc.sum(1, keepdims=True))
    usable &= inc.sum(1) > 0
    share = np.where(usable[:, None], inc_n, ms)
    basis = np.where(usable, "income", "months")
    return share, basis


def hellinger(share):
    return np.sqrt(share)


def threshold_share(share, t=0.05):
    s = np.where(share < t, 0, share)
    s = np.where(s.sum(1, keepdims=True) == 0, share, s)
    return s / s.sum(1, keepdims=True)


def context_frame(df):
    """Numeric / categorical context (not livelihood activities) for mixed-data methods."""
    edu = df.head_education.map({e: i for i, e in enumerate(EDUCATION_LEVELS)})
    return pd.DataFrame({
        "land_owned_acres": df.land_owned_acres.astype(float),
        "head_education_ord": edu.astype(float),
        "household_size": df.household_size.astype(float),
        "seasonal_migration": df.seasonal_migration.astype(float),
        "received_vocational_training": df.received_vocational_training.astype(float),
    })


def gower_matrix(binary, context: pd.DataFrame):
    """Gower distance. Activities are asymmetric binary (shared absence carries no similarity);
    numeric context is range-scaled; a variable missing for either household is skipped."""
    n = binary.shape[0]
    num = np.zeros((n, n), dtype=np.float32)
    den = np.zeros((n, n), dtype=np.float32)
    B = binary.astype(np.float32)
    for j in range(B.shape[1]):
        x = B[:, j]
        either = np.maximum.outer(x, x)                    # at least one has the activity
        diff = np.abs(x[:, None] - x[None, :])
        num += diff * either
        den += either
    for c in context.columns:
        x = context[c].to_numpy(dtype=np.float32)
        ok = ~np.isnan(x)
        rng = np.nanmax(x) - np.nanmin(x)
        if rng == 0:
            continue
        d = np.abs(x[:, None] - x[None, :]) / rng
        valid = np.outer(ok, ok)
        num += np.where(valid, d, 0)
        den += valid
    D = np.where(den > 0, num / np.maximum(den, 1e-9), 0)
    np.fill_diagonal(D, 0)
    return D


def build(df):
    share, basis = effort_share(df)
    reps = {
        "hellinger_share": hellinger(share),
        "binary": binary_matrix(df),
        "raw_share": share,
        "months_share": hellinger(months_share(df)),
        "threshold5": hellinger(threshold_share(share)),
    }
    return {"share": share, "share_basis": basis, "reps": reps, "context": context_frame(df)}


def diversity(share):
    """Normalised Shannon entropy of a household's effort mix (0 = one activity, 1 = even)."""
    p = np.clip(share, 1e-12, 1)
    h = -(np.where(share > 0, p * np.log(p), 0)).sum(1)
    return h / np.log(share.shape[1])

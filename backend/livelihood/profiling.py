"""Automatic livelihood profile for each discovered group. Names come from the data, not a list.

Definitions (shown in the UI):
- prevalence: share of the group's households that practise the activity
- dominant: prevalence >= 60%
- secondary: prevalence 25-60% and at least as common as in the rest of the population
- distinguishing: significantly over-represented vs all other households
  (Fisher exact test, Holm-corrected p < 0.01, lift >= 1.5)
"""
from collections import Counter
from itertools import combinations

import numpy as np
from scipy import stats

from .config import ACTIVITIES, ACTIVITY_IDS, EDUCATION_LEVELS

DOM, SEC = 0.60, 0.25


def _holm(p):
    p = np.asarray(p)
    order = np.argsort(p)
    adj = np.empty_like(p)
    run = 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(p) - r) * p[i]))
        adj[i] = run
    return adj


def profile_groups(df, labels, data, atypical, margin, stability_cw):
    B = data["reps"]["binary"].astype(bool)
    S = data["share"]
    basis = data["share_basis"]
    n = len(df)
    groups = [g for g in np.unique(labels) if g >= 0]
    tests = []
    for g in groups:
        m = labels == g
        for j, a in enumerate(ACTIVITY_IDS):
            a_in, a_out = B[m, j].sum(), B[~m, j].sum()
            tab = [[a_in, m.sum() - a_in], [a_out, (~m).sum() - a_out]]
            tests.append((g, a, stats.fisher_exact(tab, alternative="greater")[1]))
    adj = _holm([t[2] for t in tests])
    padj = {(g, a): p for (g, a, _), p in zip(tests, adj)}

    profiles = []
    for g in groups:
        m = labels == g
        prev = B[m].mean(0)
        prev_rest = B[~m].mean(0)
        lift = prev / np.maximum(prev_rest, 1e-9)
        share = S[m].mean(0)
        inc_m = m & (basis == "income")
        inc = S[inc_m].mean(0) if inc_m.sum() else np.full(len(ACTIVITY_IDS), np.nan)
        dom = [ACTIVITY_IDS[j] for j in np.argsort(-share) if prev[j] >= DOM]
        sec = [ACTIVITY_IDS[j] for j in np.argsort(-prev) if SEC <= prev[j] < DOM and lift[j] >= 1.0]
        dist = [ACTIVITY_IDS[j] for j in np.argsort(-lift)
                if padj[(g, ACTIVITY_IDS[j])] < 0.01 and lift[j] >= 1.5]
        sets = Counter(tuple(sorted(ACTIVITY_IDS[j] for j in np.where(row)[0])) for row in B[m])
        pairs = Counter()
        for row in B[m]:
            for p in combinations(sorted(ACTIVITY_IDS[j] for j in np.where(row)[0]), 2):
                pairs[p] += 1
        months = df.loc[m, [f"months_{a}" for a in ACTIVITY_IDS]].replace(0, np.nan)
        edu = df.loc[m, "highest_education_in_household"].value_counts(normalize=True)
        skills = df.loc[m, "existing_vocational_skill"].value_counts(normalize=True)
        # Name = dominant activities, topped up with strong secondary ones (prevalence >= 30%), max 3.
        if dom:
            parts = dom[:3] + [a for a in sec if prev[ACTIVITY_IDS.index(a)] >= 0.30][: max(0, 3 - len(dom))]
            name = " + ".join(ACTIVITIES[a]["short"] for a in parts)
        else:
            top = [ACTIVITY_IDS[j] for j in np.argsort(-prev)[:3]]
            name = "Mixed: " + ", ".join(ACTIVITIES[a]["short"] for a in top)
        profiles.append({
            "group": int(g), "name": name,
            "households": int(m.sum()), "pct_households": float(100 * m.mean()),
            "dominant_activities": dom, "secondary_activities": sec, "distinguishing_activities": dist,
            "activity_prevalence": dict(zip(ACTIVITY_IDS, prev.round(4).tolist())),
            "activity_lift": dict(zip(ACTIVITY_IDS, lift.round(3).tolist())),
            "mean_effort_share": dict(zip(ACTIVITY_IDS, share.round(4).tolist())),
            "income_share_mean": {a: (None if np.isnan(v) else round(float(v), 4)) for a, v in zip(ACTIVITY_IDS, inc)},
            "income_data_households": int(inc_m.sum()),
            "top_combinations": [{"activities": list(k), "households": v, "pct": round(100 * v / m.sum(), 1)}
                                 for k, v in sets.most_common(5)],
            "top_pairs": [{"activities": list(k), "households": v, "pct": round(100 * v / m.sum(), 1)}
                          for k, v in pairs.most_common(5)],
            "mean_activities": float(B[m].sum(1).mean()),
            "mean_months_by_activity": {a: (None if np.isnan(v) else round(float(v), 1))
                                        for a, v in zip(ACTIVITY_IDS, months.mean().to_numpy())},
            "seasonal_migration_pct": float(100 * df.loc[m, "seasonal_migration"].astype(float).mean()),
            "mgnrega_participation_pct": float(100 * (df.loc[m, "mgnrega_days_last_year"] > 0).mean()),
            "education_distribution": {e: round(float(edu.get(e, 0)), 3) for e in EDUCATION_LEVELS},
            "education_missing_pct": float(100 * df.loc[m, "head_education"].isna().mean()),
            "vocational_training_pct": float(100 * df.loc[m, "received_vocational_training"].astype(float).mean()),
            "existing_skills": {k: round(float(v), 3) for k, v in skills.items()},
            "female_headed_pct": float(100 * df.loc[m, "female_headed"].astype(float).mean()),
            "regions": df.loc[m, "region"].value_counts(normalize=True).round(3).to_dict(),
            "confidence": {"mean_assignment_margin": float(margin[m].mean()),
                           "atypical_pct": float(100 * atypical[m].mean()),
                           "clusterwise_stability_jaccard": stability_cw.get(int(g))},
        })
    # make names unique by adding the strongest distinguishing activity not already in the name
    seen = Counter(p["name"] for p in profiles)
    for p in profiles:
        if seen[p["name"]] > 1:
            extra = next((a for a in p["distinguishing_activities"] if ACTIVITIES[a]["short"] not in p["name"]), None)
            p["name"] += f" with {ACTIVITIES[extra]['short'].lower()}" if extra else f" (group {p['group'] + 1})"
    return profiles


def skill_gaps(p):
    """Gaps supported by this data only. Missing information is listed, not guessed."""
    gaps = []
    edu = p["education_distribution"]
    low = edu.get("none", 0) + edu.get("primary", 0)
    if low >= 0.30:
        gaps.append({"gap": f"{low:.0%} of households have no member educated beyond primary school",
                     "implication": "Prefer NSQF Level 2 qualifications with no or minimal schooling requirement; bundle literacy."})
    if p["vocational_training_pct"] < 15:
        gaps.append({"gap": f"Only {p['vocational_training_pct']:.0f}% of households report any vocational training",
                     "implication": "Most members would be first-time trainees; Recognition of Prior Learning can certify existing skill."})
    if p["seasonal_migration_pct"] >= 30:
        gaps.append({"gap": f"{p['seasonal_migration_pct']:.0f}% of households migrate seasonally",
                     "implication": "Schedule short courses in the months members are at home."})
    short = [a for a in p["dominant_activities"] if (p["mean_months_by_activity"].get(a) or 12) <= 5]
    if short:
        gaps.append({"gap": "Main activities last only part of the year: " + ", ".join(ACTIVITIES[a]["short"] for a in short),
                     "implication": "A complementary off-season skill could fill idle months (local demand must be checked)."})
    missing = ["wages and earnings levels", "local labour-market demand", "training-centre availability"]
    if p["income_data_households"] < 0.5 * p["households"]:
        missing.insert(0, "income by activity for most households")
    return gaps, missing

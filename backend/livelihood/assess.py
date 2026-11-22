"""Assess one household (from the form or the voice assistant) against the trained model.

Shows the measurable contrast at the heart of the project:
  1. conventional view  -> sector of the primary occupation only
  2. discovered view    -> nearest livelihood group from the household's full activity mix
  3. recommendations    -> NSQF qualifications for the household's own activities
"""
import json
import pickle

import numpy as np

from .baseline import sector_of
from .config import ACTIVITIES, ACTIVITY_IDS, ARTIFACTS
from .recommender import DISCLAIMER, for_household


def load_model(path=ARTIFACTS / "latest"):
    with open(path / "model.pkl", "rb") as f:
        model = pickle.load(f)
    results = json.loads((path / "results.json").read_text(encoding="utf-8"))
    return model, results


def effort_vector(activities, months=None):
    """Share of effort per activity. Months are used when given for every activity; otherwise
    activities without months get equal weight, and that assumption is reported."""
    months = months or {}
    v = np.zeros(len(ACTIVITY_IDS))
    missing = [a for a in activities if not months.get(a)]
    for a in activities:
        v[ACTIVITY_IDS.index(a)] = months.get(a) or (np.mean([m for m in months.values() if m]) if months else 1.0)
    assumption = None
    if missing:
        assumption = ("Months not given for " + ", ".join(ACTIVITIES[a]["short"].lower() for a in missing)
                      + "; those activities were weighted equally to the others.")
    return v / v.sum(), assumption


def assess(household, model=None, results=None):
    if model is None:
        model, results = load_model()
    acts = [a for a in household.get("activities", []) if a in ACTIVITY_IDS]
    if not acts:
        raise ValueError("At least one livelihood activity is required.")
    share, assumption = effort_vector(acts, household.get("months"))
    x = np.sqrt(share)
    C = np.asarray(model["centroids_hellinger"])
    d = np.sqrt(((C - x) ** 2).sum(1))
    order = np.argsort(d)
    g = int(order[0])
    margin = float(1 - d[order[0]] / max(d[order[1]], 1e-9))
    thr = model["atypical_threshold_by_group"]
    atypical = bool(d[g] > thr.get(g, thr.get(str(g), np.inf)))
    prof = next(p for p in results["profiles"] if p["group"] == g)
    primary = household.get("primary_occupation") or ACTIVITY_IDS[int(np.argmax(share))]
    sector = sector_of(primary)
    hidden = [a for a in acts if ACTIVITIES[a]["sector"] != sector]
    recs = for_household(acts, household.get("highest_education_in_household"))
    return {
        "conventional": {"primary_occupation": primary, "sector": sector,
                         "activities_hidden_by_sector_label": hidden,
                         "explanation": (f"Grouped only by primary occupation, this household is '{sector}'. "
                                         f"{len(hidden)} of its {len(acts)} activities fall outside that label.")},
        "discovered": {"group": g, "group_name": prof["name"], "group_households": prof["households"],
                       "distance": float(d[g]), "assignment_margin": margin,
                       "confidence": "high" if margin >= 0.3 and not atypical else "medium" if margin >= 0.1 else "low",
                       "atypical": atypical,
                       "runner_up": {"group": int(order[1]),
                                     "group_name": next(p["name"] for p in results["profiles"] if p["group"] == int(order[1]))},
                       "effort_share": {a: round(float(share[ACTIVITY_IDS.index(a)]), 3) for a in acts},
                       "assumption": assumption,
                       "group_dominant_activities": prof["dominant_activities"],
                       "group_secondary_activities": prof["secondary_activities"],
                       "shared_with_group": [a for a in acts if prof["activity_prevalence"][a] >= 0.25],
                       "data_source_of_groups": results["meta"]["data_source"]},
        "recommendations": recs, "disclaimer": DISCLAIMER,
    }

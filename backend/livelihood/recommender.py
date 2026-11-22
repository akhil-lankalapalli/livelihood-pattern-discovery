"""NSQF-aligned skill recommendations for groups and for single households.

Every recommendation carries: qualification title, NQR code, NSQF level, sector, hours, entry
requirement, validity on NQR, the reason, an evidence status and a confidence level.
Recommendations are planning aids. They are never a promise of employment.

Evidence status:
  "Data-supported"           the activity behind it is dominant/secondary in the group (prevalence shown)
  "Needs local validation"   diversification; depends on local demand or training supply we do not observe
Confidence (high / medium / low): combines the evidence status, the share of households meeting the
entry requirement, and whether the qualification is currently valid on NQR.
Training providers are NOT verified by this platform; planners must check Skill India Digital Hub.
"""
import numpy as np

from .config import ACTIVITIES, EDUCATION_TO_CLASS
from .nsqf.skill_map import SEASONAL_DIVERSIFY, SKILL_MAP, catalog, entry_requirement, is_valid
from .profiling import skill_gaps

PROVIDER_NOTE = "Not verified by this platform - check accredited centres on Skill India Digital Hub (skillindiadigital.gov.in)."
DISCLAIMER = "Recommendations are planning aids based on livelihood patterns. They do not guarantee employment or income."


def _eligible_share(edu_dist, req_class):
    if req_class is None:
        return None
    return float(sum(v for e, v in edu_dist.items() if EDUCATION_TO_CLASS[e] >= req_class))


def _qual_record(qid):
    cat, retrieved = catalog()
    q = cat[qid]
    req_class, req_text = entry_requirement(q)
    valid = is_valid(q)
    return q, req_class, req_text, valid, retrieved


def _confidence(status, eligible, valid):
    score = 2 if status == "Data-supported" else 1
    if eligible is not None and eligible < 0.4:
        score -= 1
    if valid is False:
        score -= 1
    return {2: "high", 1: "medium"}.get(score, "low")


def _rec(qid, relation, activity, reason, status, edu_dist, households_with_activity=None):
    q, req_class, req_text, valid, retrieved = _qual_record(qid)
    eligible = _eligible_share(edu_dist, req_class) if edu_dist else None
    return {
        "nqr_id": qid, "qualification": q["title"], "nqr_code": q["nqr_code"],
        "nsqf_level": q["nsqf_level"], "sector": q["sector"], "awarding_body": q["awarding_body"],
        "occupation": q.get("proposed_occupation"), "hours": q.get("max_hours"),
        "entry_requirement": req_text, "eligible_household_share": eligible,
        "valid_till": q.get("valid_till"), "currently_valid_on_nqr": valid,
        "validity_note": None if valid is not False else
            f"Validity on NQR ended {q['valid_till']}; check NQR for a newer version before use.",
        "source_url": q["source_url"], "retrieved_on": retrieved,
        "activity": activity, "activity_label": ACTIVITIES[activity]["short"] if activity else None,
        "relation": relation, "reason": reason, "evidence_status": status,
        "confidence": _confidence(status, eligible, valid),
        "estimated_trainee_households": households_with_activity,
        "training_provider": PROVIDER_NOTE,
    }


def for_group(p, max_per_activity=3):
    recs, seen = [], set()
    edu = p["education_distribution"]
    n = p["households"]
    low_edu = edu.get("none", 0) + edu.get("primary", 0) >= 0.30

    def add(acts, tier):
        for a in acts:
            prev = p["activity_prevalence"][a]
            hh = int(round(prev * n))
            options = SKILL_MAP.get(a, [])
            # For low-education groups put qualifications with low entry requirements first.
            options = sorted(options, key=lambda o: (entry_requirement(catalog()[0][o[0]])[0] or 99) if low_edu else 0)
            # currently valid qualifications first
            options = sorted(options, key=lambda o: is_valid(catalog()[0][o[0]]) is False)
            k = 0
            for qid, rel in options:
                if qid in seen or k >= max_per_activity:
                    continue
                status = "Data-supported" if rel != "diversify" else "Needs local validation"
                verb = {"strengthen": "builds skill in", "value_add": "adds value to",
                        "diversify": "offers an alternative to"}[rel]
                reason = (f"{prev:.0%} of households in this group practise {ACTIVITIES[a]['short'].lower()} "
                          f"({tier} activity); this qualification {verb} that work.")
                recs.append(_rec(qid, rel, a, reason, status, edu, hh))
                seen.add(qid)
                k += 1

    add(p["dominant_activities"], "dominant")
    add(p["secondary_activities"], "secondary")
    if p["seasonal_migration_pct"] >= 30 or any(
            (p["mean_months_by_activity"].get(a) or 12) <= 5 for a in p["dominant_activities"]):
        for qid, rel in SEASONAL_DIVERSIFY:
            if qid in seen:
                continue
            reason = ("Members are idle or migrate for part of the year; an off-season skill may add income. "
                      "Local demand for this trade is not observed in the data.")
            recs.append(_rec(qid, rel, None, reason, "Needs local validation", edu, None))
            seen.add(qid)
            break
    gaps, missing = skill_gaps(p)
    return {"group": p["group"], "name": p["name"], "recommendations": recs, "skill_gaps": gaps,
            "missing_information": missing, "disclaimer": DISCLAIMER}


def for_household(activities, education=None, max_per_activity=2):
    """Recommendations from a single household's own stated activities and education."""
    edu = {e: (1.0 if e == education else 0.0) for e in EDUCATION_TO_CLASS} if education else None
    recs, seen = [], set()
    for a in activities:
        for qid, rel in SKILL_MAP.get(a, [])[: max_per_activity + 2]:
            if qid in seen or sum(r["activity"] == a for r in recs) >= max_per_activity:
                continue
            status = "Data-supported" if rel != "diversify" else "Needs local validation"
            r = _rec(qid, rel, a, f"The household reports {ACTIVITIES[a]['short'].lower()}; "
                     f"this qualification {'builds on' if rel != 'diversify' else 'is an alternative to'} it.",
                     status, edu)
            if edu and r["eligible_household_share"] == 0.0:
                r["eligibility_note"] = "Reported education is below the lowest listed entry requirement."
                r["confidence"] = "low"
            recs.append(r)
            seen.add(qid)
    recs.sort(key=lambda r: ({"high": 0, "medium": 1, "low": 2}[r["confidence"]], r["nsqf_level"] or 9))
    return recs


def training_plan(group_recs):
    """Planner view: estimated (not confirmed) trainee households per qualification across groups."""
    rows = {}
    for g in group_recs:
        for r in g["recommendations"]:
            row = rows.setdefault(r["nqr_id"], {k: r[k] for k in (
                "nqr_id", "qualification", "nqr_code", "nsqf_level", "sector", "currently_valid_on_nqr", "source_url")}
                | {"groups": [], "estimated_trainee_households": 0, "evidence": set()})
            row["groups"].append(g["name"])
            row["estimated_trainee_households"] += r["estimated_trainee_households"] or 0
            row["evidence"].add(r["evidence_status"])
    out = []
    for r in rows.values():
        r["evidence"] = sorted(r["evidence"])
        r["demand_type"] = "Estimated from livelihood patterns (not confirmed demand)"
        out.append(r)
    return sorted(out, key=lambda r: -r["estimated_trainee_households"])

"""REST API for the Livelihood Intelligence Platform. Routes only orchestrate; ML lives in `livelihood`.

Run (from backend/):  uvicorn api.main:app --port 8000
If frontend/dist exists it is served at "/", so the whole platform runs from one command.
"""
import io
import json
import os
from collections import Counter
from functools import lru_cache
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from livelihood import db
from livelihood.assess import assess, load_model
from livelihood.config import ACTIVITIES, ACTIVITY_IDS, ARTIFACTS, CENSUS_REPORTS, EDUCATION_LEVELS, ROOT, SECTORS
from livelihood.nsqf.skill_map import SKILL_MAP, catalog, entry_requirement, is_valid
from livelihood.reporting import csv_exports, pdf_report
from livelihood.voice.dialogue import Session

app = FastAPI(title="Livelihood Pattern Discovery API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])
SESSIONS: Dict[str, Session] = {}


@lru_cache
def artifacts():
    model, results = load_model(ARTIFACTS / "latest")
    hh = pd.read_csv(ARTIFACTS / "latest" / "households_assigned.csv")
    results["method_table"] = pd.read_csv(ARTIFACTS / "latest" / "method_comparison.csv").replace({np.nan: None}).to_dict("records")
    results["k_scan"] = pd.read_csv(ARTIFACTS / "latest" / "k_scan.csv").replace({np.nan: None}).to_dict("records")
    return model, results, hh


def require_admin(x_api_key: Optional[str] = Header(default=None)):
    key = os.environ.get("LIVELIHOOD_ADMIN_KEY")
    if not key or x_api_key != key:
        raise HTTPException(403, "Household-level export needs an authorised API key (set LIVELIHOOD_ADMIN_KEY).")


# ----------------------------------------------------------------------------- schemas
class HouseholdIn(BaseModel):
    activities: List[str] = Field(min_length=1)
    primary_occupation: Optional[str] = None
    months: Dict[str, int] = {}
    seasonal_migration: Optional[bool] = None
    highest_education_in_household: Optional[str] = None
    existing_vocational_skill: Optional[str] = None
    received_vocational_training: Optional[bool] = None
    household_size: Optional[int] = Field(default=None, ge=1, le=30)
    region: Optional[str] = None

    @field_validator("activities")
    @classmethod
    def known(cls, v):
        bad = [a for a in v if a not in ACTIVITY_IDS]
        if bad:
            raise ValueError(f"unknown activities: {bad}")
        return list(dict.fromkeys(v))

    @field_validator("months")
    @classmethod
    def months_ok(cls, v):
        for a, m in v.items():
            if a not in ACTIVITY_IDS or not 1 <= int(m) <= 12:
                raise ValueError("months must be 1-12 for listed activities")
        return v

    @field_validator("highest_education_in_household")
    @classmethod
    def edu_ok(cls, v):
        if v is not None and v not in EDUCATION_LEVELS:
            raise ValueError(f"education must be one of {EDUCATION_LEVELS}")
        return v


class SaveIn(BaseModel):
    household: HouseholdIn
    consent: bool
    channel: str = "form"
    language: str = "en"


class TurnIn(BaseModel):
    session_id: str
    text: str = Field(max_length=1000)


# ----------------------------------------------------------------------------- helpers
def _filter(hh, region=None, block=None, education=None, activity=None, group=None):
    m = pd.Series(True, index=hh.index)
    if region:
        m &= hh.region == region
    if block:
        m &= hh.block == block
    if education:
        m &= hh.highest_education_in_household == education
    if activity:
        m &= hh[f"act_{activity}"] == 1
    if group is not None:
        m &= hh.group == group
    return hh[m]


def _taxonomy():
    return [{"id": a, **v} for a, v in ACTIVITIES.items()]


# ----------------------------------------------------------------------------- routes
@app.get("/api/health")
def health():
    _, r, hh = artifacts()
    return {"status": "ok", "data_source": r["meta"]["data_source"], "households": len(hh),
            "pipeline_version": r["meta"]["pipeline_version"]}


@app.get("/api/meta")
def meta():
    _, r, hh = artifacts()
    return {"activities": _taxonomy(), "sectors": SECTORS, "education_levels": EDUCATION_LEVELS,
            "regions": sorted(hh.region.unique().tolist()),
            "blocks": {k: sorted(v.unique().tolist()) for k, v in hh.groupby("region").block},
            "groups": [{"group": p["group"], "name": p["name"]} for p in r["profiles"]],
            "data_source": r["meta"]["data_source"], "run": r["meta"]}


@app.get("/api/overview")
def overview():
    _, r, hh = artifacts()
    acts = hh[[f"act_{a}" for a in ACTIVITY_IDS]]
    comp = r["comparison"]
    return {
        "data_source": r["meta"]["data_source"],
        "households": int(len(hh)), "activities_tracked": len(ACTIVITY_IDS),
        "activities_observed": int((acts.sum() > 0).sum()),
        "groups": r["chosen"]["k"], "method": r["chosen"]["method_label"],
        "avg_activities_per_household": float(hh.n_activities.mean()),
        "multi_activity_pct": float(100 * (hh.n_activities >= 2).mean()),
        "distinct_combinations": int(acts.astype(str).agg("".join, axis=1).nunique()),
        "primary_occupation_distribution": comp["baseline"]["groups"],
        "activities_per_household_distribution": hh.n_activities.value_counts().sort_index().to_dict(),
        "activity_prevalence": {a: float(acts[f"act_{a}"].mean()) for a in ACTIVITY_IDS},
        "diversity_mean_entropy": float(np.mean([p["mean_entropy"] for p in r["profiles"]])),
        "training_pathways": len(r["training_plan"]),
        "silhouette": comp["model"]["internal"]["silhouette_common"],
        "baseline_silhouette": comp["baseline"]["internal"]["silhouette_common"],
        "bootstrap_ari": comp["model"]["stability"]["bootstrap_ari_mean"],
        "coverage_model": comp["model"]["information"]["activity_coverage"],
        "coverage_baseline": comp["baseline"]["information"]["activity_coverage"],
        "group_sizes": [{"group": p["group"], "name": p["name"], "households": p["households"]} for p in r["profiles"]],
        "atypical_households": r["atypical_households"],
    }


@app.get("/api/discovery")
def discovery(region: Optional[str] = None, block: Optional[str] = None, education: Optional[str] = None,
              activity: Optional[str] = None, group: Optional[int] = None, projection: str = "umap"):
    _, r, hh = artifacts()
    d = _filter(hh, region, block, education, activity, group)
    if d.empty:
        return {"n": 0}
    B = d[[f"act_{a}" for a in ACTIVITY_IDS]].to_numpy()
    combos = Counter(tuple(a for a, x in zip(ACTIVITY_IDS, row) if x) for row in B)
    cooc = (B.T @ B).astype(int)
    px, py = (("umap_x", "umap_y") if projection == "umap" and "umap_x" in d else ("pca_x", "pca_y"))
    pts = d.sample(min(len(d), 2500), random_state=0)
    sizes = d.group.value_counts().sort_index()
    return {
        "n": int(len(d)),
        "combinations": [{"activities": list(k), "households": v} for k, v in combos.most_common(20)],
        "cooccurrence": cooc.tolist(), "activity_ids": ACTIVITY_IDS,
        "prevalence": B.mean(0).round(4).tolist(),
        "group_distribution": [{"group": int(g), "households": int(n)} for g, n in sizes.items()],
        "baseline_vs_group": pd.crosstab(d.baseline_group, d.group).to_dict(orient="index"),
        "projection": projection if px.startswith(projection) else "pca",
        "points": [[round(x, 3), round(y, 3), int(g), int(a)] for x, y, g, a in
                   zip(pts[px], pts[py], pts.group, pts.atypical)],
        "by_region": pd.crosstab(d.region, d.group).to_dict(orient="index"),
    }


@app.get("/api/clusters")
def clusters():
    _, r, hh = artifacts()
    # group similarity: cosine similarity of mean effort-share profiles
    P = np.array([[p["mean_effort_share"][a] for a in ACTIVITY_IDS] for p in r["profiles"]])
    Pn = P / np.linalg.norm(P, axis=1, keepdims=True)
    return {"profiles": r["profiles"], "similarity": (Pn @ Pn.T).round(3).tolist(),
            "atypical_households": r["atypical_households"], "data_source": r["meta"]["data_source"]}


@app.get("/api/evaluation")
def evaluation():
    _, r, _ = artifacts()
    return {k: r[k] for k in ("chosen", "comparison", "robustness_ari", "feature_importance", "context_eta_squared",
                              "method_table", "k_scan", "pca_explained_variance", "atypical_households")} | {
        "selection_rule": r["meta"]["selection_rule"], "thresholds": r["meta"]["thresholds"],
        "data_source": r["meta"]["data_source"]}


@app.get("/api/recommendations")
def recommendations():
    _, r, _ = artifacts()
    return {"groups": r["recommendations"], "training_plan": r["training_plan"],
            "profiles": [{"group": p["group"], "name": p["name"], "households": p["households"],
                          "regions": p["regions"]} for p in r["profiles"]],
            "data_source": r["meta"]["data_source"]}


@app.get("/api/nsqf/catalog")
def nsqf_catalog():
    cat, retrieved = catalog()
    mapped = {}
    for a, lst in SKILL_MAP.items():
        for qid, rel in lst:
            mapped.setdefault(qid, []).append({"activity": a, "relation": rel})
    out = []
    for qid, q in cat.items():
        out.append({**{k: q[k] for k in ("nqr_id", "title", "nqr_code", "nsqf_level", "sector", "max_hours",
                                         "awarding_body", "valid_till", "source_url")},
                    "entry_requirement": entry_requirement(q)[1], "currently_valid": is_valid(q),
                    "mapped_activities": mapped.get(qid, [])})
    return {"retrieved_on": retrieved, "source": "National Qualifications Register (NCVET), www.nqr.gov.in",
            "qualifications": sorted(out, key=lambda q: (q["sector"] or "", q["nsqf_level"] or 0))}


@app.get("/api/data-sources")
def data_sources():
    _, r, _ = artifacts()
    census = None
    try:
        census = {"groups": json.loads((CENSUS_REPORTS / "groups.json").read_text(encoding="utf-8")),
                  "metrics": json.loads((CENSUS_REPORTS / "metrics.json").read_text(encoding="utf-8"))}
    except FileNotFoundError:
        pass
    cat, retrieved = catalog()
    return {
        "data_quality": r["data_quality"], "share_basis_counts": r["share_basis_counts"], "run": r["meta"],
        "census_track": census,
        "sources": [
            {"name": "Synthetic demonstration households", "role": "Household-level clustering, demos and tests",
             "source": "Generated by livelihood/data/synthetic.py (seeded)", "licence": "Project code (no real data)",
             "retrieved": "generated", "coverage": "4 demo regions, 12 demo blocks (fictional)",
             "granularity": "Household", "status": "SYNTHETIC - not real households",
             "features": "15 activity indicators, months and income share per activity, education, land, skills, training, migration",
             "limitations": "Structure is planted by the generator; results demonstrate the method, not facts about any population."},
            {"name": "Census of India 2011 - Primary Census Abstract for Scheduled Castes", "role": "Real-data validation track (block level)",
             "source": "Office of the Registrar General & Census Commissioner, censusindia.gov.in", "licence": "Government open data (public tables)",
             "retrieved": "2026-11-23", "coverage": "6 states, 1,721 rural sub-districts", "granularity": "Sub-district aggregate (not households)",
             "status": "REAL - aggregate", "features": "SC main/marginal workers by cultivator, agricultural labourer, household industry, other; literacy",
             "limitations": "2011; aggregates cannot describe individual households; 'other workers' is a broad bucket."},
            {"name": "National Qualifications Register (NQR)", "role": "Verified NSQF qualifications",
             "source": "NCVET, www.nqr.gov.in", "licence": "Public register", "retrieved": retrieved,
             "coverage": f"{len(cat)} qualifications fetched", "granularity": "Qualification",
             "status": "REAL - verified per record (source URL stored)",
             "features": "NQR code, NSQF level, sector, hours, eligibility, awarding body, validity",
             "limitations": "Validity dates change; some fetched qualifications have expired and are flagged."},
            {"name": "Periodic Labour Force Survey (PLFS) unit-level data", "role": "Planned real household source",
             "source": "MoSPI, microdata.gov.in (free registration)", "licence": "MoSPI terms of use", "retrieved": "not downloaded",
             "coverage": "All-India sample of households", "granularity": "Person / household",
             "status": "ADAPTER READY - data not included", "features": "Principal & subsidiary activity status with NIC industry, education, vocational training, social group as recorded",
             "limitations": "No months-per-activity or income shares by activity; adapter tested only on a fixture."},
        ],
    }


@app.get("/api/demo-case")
def demo_case():
    """A multi-activity household (synthetic) that the primary-occupation view misdescribes."""
    _, r, hh = artifacts()
    acts = hh[[f"act_{a}" for a in ACTIVITY_IDS]]
    sectors = acts.apply(lambda row: len({ACTIVITIES[a]["sector"] for a in ACTIVITY_IDS if row[f"act_{a}"]}), axis=1)
    cand = hh[(hh.n_activities >= 3) & (sectors >= 3) & (hh.assignment_margin >= 0.25) & (~hh.atypical)
              & hh.primary_occupation.notna()]
    row = cand.sort_values(["assignment_margin", "household_id"], ascending=[False, True]).iloc[0]
    activities = [a for a in ACTIVITY_IDS if row[f"act_{a}"] == 1]
    months = {}
    raw = pd.read_csv(ROOT / "data" / "demo" / "households_SYNTHETIC_DEMO.csv").set_index("household_id")
    if row.household_id in raw.index:
        rr = raw.loc[row.household_id]
        rr = rr.iloc[0] if isinstance(rr, pd.DataFrame) else rr
        months = {a: int(rr[f"months_{a}"]) for a in activities if pd.notna(rr[f"months_{a}"]) and rr[f"months_{a}"] > 0}
        edu = rr["highest_education_in_household"]
    else:
        edu = None
    hhin = {"activities": activities, "months": months, "primary_occupation": row.primary_occupation,
            "highest_education_in_household": edu if isinstance(edu, str) else None}
    return {"household_id": row.household_id, "data_source": row.data_source, "input": hhin,
            "assessment": assess(hhin, *artifacts()[:2])}


@app.post("/api/assess")
def assess_household(h: HouseholdIn):
    model, r, _ = artifacts()
    try:
        return assess(h.model_dump(), model, r)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.post("/api/households")
def save_household(body: SaveIn):
    if not body.consent:
        raise HTTPException(400, "Consent is required before saving.")
    model, r, _ = artifacts()
    a = assess(body.household.model_dump(), model, r)
    rid = db.save(body.household.model_dump(), a, body.channel, body.language, True)
    return {"id": rid, "data_source": "USER_ENTERED", "assessment": a}


@app.post("/api/assistant/start")
def assistant_start(lang: str = Query("en")):
    s = Session(lang)
    SESSIONS[s.id] = s
    return s.start()


@app.post("/api/assistant/turn")
def assistant_turn(t: TurnIn):
    s = SESSIONS.get(t.session_id)
    if not s:
        raise HTTPException(404, "Session expired. Start again.")
    out = s.turn(t.text)
    if s.confirmed and s.slots["activities"]:
        model, r, _ = artifacts()
        hh = {k: s.slots[k] for k in ("activities", "primary_occupation", "months", "seasonal_migration",
                                      "highest_education_in_household", "existing_vocational_skill",
                                      "received_vocational_training")}
        a = assess(hh, model, r)
        out["saved_id"] = db.save(hh, a, "voice", s.lang, True)
        out["assessment"] = a
        SESSIONS.pop(s.id, None)
    return out


@app.get("/api/reports/pdf")
def report_pdf():
    _, r, _ = artifacts()
    pdf = pdf_report(r)
    name = "livelihood_report_SYNTHETIC_DEMO.pdf" if r["meta"]["data_source"] == "SYNTHETIC_DEMO" else "livelihood_report.pdf"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename={name}"})


@app.get("/api/exports/{name}")
def export_csv(name: str):
    _, r, _ = artifacts()
    files = csv_exports(r)
    if name not in files:
        raise HTTPException(404, f"Available: {list(files)}")
    buf = io.StringIO()
    files[name].to_csv(buf, index=False)
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={name}"})


@app.get("/api/exports-restricted/households.csv", dependencies=[Depends(require_admin)])
def export_households():
    return FileResponse(ARTIFACTS / "latest" / "households_assigned.csv", filename="households_assigned.csv")


DIST = ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = DIST / path
        return FileResponse(f if path and f.is_file() else DIST / "index.html")

"""API and frontend-integration contract (uses the committed artifacts in artifacts/latest)."""
import os

import pytest
from fastapi.testclient import TestClient

from livelihood.config import ARTIFACTS

pytestmark = pytest.mark.skipif(not (ARTIFACTS / "latest" / "results.json").exists(), reason="run the pipeline first")


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    os.environ["LIVELIHOOD_DB_URL"] = f"sqlite:///{tmp_path_factory.mktemp('db') / 'test.sqlite3'}"
    from api.main import app
    return TestClient(app)


def test_health_and_meta(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["data_source"] == "SYNTHETIC_DEMO"
    m = client.get("/api/meta").json()
    assert len(m["activities"]) == 15 and m["groups"]


@pytest.mark.parametrize("path,keys", [
    ("/api/overview", ["households", "groups", "avg_activities_per_household", "primary_occupation_distribution"]),
    ("/api/discovery", ["cooccurrence", "combinations", "points", "baseline_vs_group"]),
    ("/api/clusters", ["profiles", "similarity"]),
    ("/api/evaluation", ["comparison", "method_table", "k_scan", "robustness_ari"]),
    ("/api/recommendations", ["groups", "training_plan"]),
    ("/api/nsqf/catalog", ["qualifications", "retrieved_on"]),
    ("/api/data-sources", ["sources", "data_quality"]),
    ("/api/demo-case", ["input", "assessment"]),
])
def test_frontend_contract(client, path, keys):
    r = client.get(path)
    assert r.status_code == 200, r.text
    for k in keys:
        assert k in r.json()


def test_overview_numbers_match_artifacts(client):
    import pandas as pd
    o = client.get("/api/overview").json()
    hh = pd.read_csv(ARTIFACTS / "latest" / "households_assigned.csv")
    assert o["households"] == len(hh) == hh.household_id.nunique()        # no double counting
    assert abs(o["avg_activities_per_household"] - hh.n_activities.mean()) < 1e-9


def test_discovery_filters(client):
    d = client.get("/api/discovery", params={"activity": "dairy", "group": 1}).json()
    assert d["n"] > 0
    i = d["activity_ids"].index("dairy")
    assert d["cooccurrence"][i][i] == d["n"]          # every filtered household does dairy


def test_assess_shows_conventional_vs_discovered(client):
    r = client.post("/api/assess", json={"activities": ["crop_farming", "dairy", "agri_labour"], "primary_occupation": "crop_farming",
                                         "months": {"crop_farming": 7, "dairy": 12, "agri_labour": 3}}).json()
    assert r["conventional"]["sector"] == "Agriculture"
    assert set(r["conventional"]["activities_hidden_by_sector_label"]) == {"dairy", "agri_labour"}
    assert "group_name" in r["discovered"] and r["recommendations"]


def test_validation_rejects_bad_input(client):
    assert client.post("/api/assess", json={"activities": ["astrology"]}).status_code == 422
    assert client.post("/api/assess", json={"activities": ["dairy"], "months": {"dairy": 20}}).status_code == 422


def test_saving_requires_consent(client):
    body = {"household": {"activities": ["dairy"]}, "consent": False}
    assert client.post("/api/households", json=body).status_code == 400
    body["consent"] = True
    r = client.post("/api/households", json=body).json()
    assert r["data_source"] == "USER_ENTERED" and r["id"] >= 1


def test_voice_assistant_round_trip(client):
    s = client.post("/api/assistant/start", params={"lang": "en"}).json()
    sid = s["session_id"]
    for t in ["yes", "tailoring and a small shop", "no", "tailoring", "ten", "twelve", "no", "10th", "tailoring", "no"]:
        out = client.post("/api/assistant/turn", json={"session_id": sid, "text": t}).json()
    assert out["state"] == "confirm"
    out = client.post("/api/assistant/turn", json={"session_id": sid, "text": "yes"}).json()
    assert out["confirmed"] and out["saved_id"] >= 1 and out["assessment"]["discovered"]["group_name"]


def test_reports_and_exports(client):
    pdf = client.get("/api/reports/pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    for n in ("cluster_summary.csv", "recommendations.csv", "skill_plan.csv"):
        r = client.get(f"/api/exports/{n}")
        assert r.status_code == 200 and "SYNTHETIC_DEMO" in r.text or n == "skill_plan.csv"


def test_household_export_is_restricted(client):
    os.environ.pop("LIVELIHOOD_ADMIN_KEY", None)
    assert client.get("/api/exports-restricted/households.csv").status_code == 403

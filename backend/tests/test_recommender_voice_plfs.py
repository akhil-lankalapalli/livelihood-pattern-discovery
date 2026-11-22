"""Skill knowledge base integrity, recommendations, voice extraction and the PLFS adapter."""
import datetime as dt

import pandas as pd

from livelihood.config import ACTIVITY_IDS
from livelihood.data.plfs_adapter import activity_for, to_households
from livelihood.nsqf.skill_map import SEASONAL_DIVERSIFY, SKILL_MAP, catalog, is_valid
from livelihood.recommender import for_household
from livelihood.voice import nlu
from livelihood.voice.dialogue import Session


# ---------------- knowledge base ----------------
def test_every_mapped_qualification_is_a_verified_nqr_record():
    cat, retrieved = catalog()
    ids = {q for lst in SKILL_MAP.values() for q, _ in lst} | {q for q, _ in SEASONAL_DIVERSIFY}
    assert ids <= set(cat), f"unverified ids: {ids - set(cat)}"
    for qid in ids:
        q = cat[qid]
        assert q["source_url"].endswith(str(qid))
        assert q["nqr_code"] and q["nsqf_level"] is not None and q["title"]
    assert retrieved


def test_every_activity_has_at_least_one_pathway():
    assert set(SKILL_MAP) == set(ACTIVITY_IDS)


def test_household_recommendations_copy_catalog_fields_exactly():
    cat, _ = catalog()
    recs = for_household(["dairy", "agri_labour"], "primary")
    assert recs
    for r in recs:
        q = cat[r["nqr_id"]]
        assert r["nqr_code"] == q["nqr_code"] and r["nsqf_level"] == q["nsqf_level"] and r["qualification"] == q["title"]
        assert r["activity"] in ("dairy", "agri_labour")
        assert "not verified" in r["training_provider"].lower()


def test_expired_qualifications_are_flagged():
    cat, _ = catalog()
    expired = [q for q in cat.values() if is_valid(q, dt.date(2026, 11, 23)) is False]
    assert expired, "the catalog fetched on 2026-11-23 contains expired qualifications"
    recs = for_household(["repair_services"], "secondary")
    for r in recs:
        if r["currently_valid_on_nqr"] is False:
            assert r["validity_note"]


# ---------------- voice understanding ----------------
def test_english_activity_extraction():
    acts, ev = nlu.extract_activities("We do farming on our own land, keep two cows and I work as a mason in construction")
    assert set(acts) == {"crop_farming", "dairy", "construction_labour"}
    assert ev["dairy"] in ("cows", "cow")


def test_hindi_activity_extraction():
    acts, _ = nlu.extract_activities("हम खेत मजदूरी करते हैं, बकरी पालते हैं और मनरेगा में काम करते हैं")
    assert set(acts) == {"agri_labour", "small_livestock", "public_works"}


def test_nothing_is_invented_from_unrelated_speech():
    acts, _ = nlu.extract_activities("the weather is nice today")
    assert acts == []
    assert nlu.extract_number("I am not sure") is None
    assert nlu.extract_education("hello") == (None, None)


def test_numbers_yes_no_and_education():
    assert nlu.extract_number("about four months") == 4
    assert nlu.extract_number("साल भर") == 12
    assert nlu.extract_number("chaar mahine") == 4
    assert nlu.yes_no("हाँ") is True and nlu.yes_no("nahi") is False and nlu.yes_no("maybe") is None
    assert nlu.extract_education("my son passed 10th")[0] == "secondary"
    assert nlu.extract_education("कोई स्कूल नहीं गया")[0] == "none"


def _run(lang, turns):
    s = Session(lang)
    s.start()
    out = None
    for t in turns:
        out = s.turn(t)
    return s, out


def test_dialogue_full_flow_english():
    s, out = _run("en", ["yes", "we do farm labour and keep goats", "no", "farm labour", "five", "all year",
                         "yes", "8th class", "no", "no", "yes"])
    assert s.confirmed and out["state"] == "saved"
    assert s.slots["activities"] == ["agri_labour", "small_livestock"]
    assert s.slots["primary_occupation"] == "agri_labour"
    assert s.slots["months"] == {"agri_labour": 5, "small_livestock": 12}
    assert s.slots["highest_education_in_household"] == "middle"


def test_dialogue_hindi_and_no_save_without_confirmation():
    s, out = _run("hi", ["हाँ", "खेती और दूध", "नहीं", "खेती", "छह", "बारह महीने", "नहीं", "दसवीं", "सिलाई", "नहीं", "नहीं"])
    assert not s.confirmed and out["state"] == "activities"    # "no" at confirmation restarts, saves nothing
    s2, out2 = _run("hi", ["नहीं"])
    assert out2["done"] and not s2.confirmed                     # no consent -> nothing collected


# ---------------- PLFS adapter ----------------
def test_plfs_status_and_nic_mapping():
    assert activity_for(11, 1111) == "crop_farming"
    assert activity_for(11, 1410) == "dairy"
    assert activity_for(11, 1440) == "small_livestock"
    assert activity_for(51, 1111) == "agri_labour"
    assert activity_for(51, 41001) == "construction_labour"
    assert activity_for(41, 84111) == "public_works"
    assert activity_for(31, 85000) == "salaried"
    assert activity_for(11, 47110) == "petty_trade"
    assert activity_for(11, 14101) == "tailoring"


def test_plfs_person_records_become_multi_activity_households():
    persons = pd.DataFrame([
        {"hhid": 1, "person_no": 1, "principal_status": 11, "principal_nic": 1111, "subsidiary_status": 51, "subsidiary_nic": 41001, "general_education": 7, "vocational_training": 6, "social_group": 2, "state": 9, "district": 1},
        {"hhid": 1, "person_no": 2, "principal_status": 11, "principal_nic": 1410, "subsidiary_status": None, "subsidiary_nic": None, "general_education": 5, "vocational_training": 6, "social_group": 2, "state": 9, "district": 1},
        {"hhid": 2, "person_no": 1, "principal_status": 31, "principal_nic": 85000, "subsidiary_status": None, "subsidiary_nic": None, "general_education": 11, "vocational_training": 1, "social_group": 9, "state": 9, "district": 1},
    ])
    hh = to_households(persons, only_social_group=2)
    assert list(hh.household_id) == ["PLFS-1"]
    r = hh.iloc[0]
    assert r.act_crop_farming == 1 and r.act_dairy == 1 and r.act_construction_labour == 1
    assert r.data_source == "PLFS" and r.highest_education_in_household == "middle"

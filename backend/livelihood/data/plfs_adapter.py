"""Adapter: Periodic Labour Force Survey (PLFS) person-level records -> household activity schema.

PLFS unit-level data is published by MoSPI (https://microdata.gov.in) and needs a free account.
It is NOT included in this repository. After download, convert the person-level fixed-width file to
CSV with the official layout, and keep at least the columns in REQUIRED (renaming is done here).

STATUS: written against the published PLFS code lists, tested only on a small hand-made fixture
(tests/test_plfs_adapter.py). Check it against the actual layout of the round you download.

Mapping (usual principal and subsidiary status, NIC-2008 industry codes):
  status 11/12/21 (self-employed)  + NIC 011-013 crops        -> crop_farming
                                    + NIC 0141 cattle/buffalo -> dairy
                                    + NIC 0142-0149 other animals -> small_livestock
                                    + NIC 02 forestry          -> forest_produce
                                    + NIC 03 fishing           -> fishing
                                    + NIC 13,15,16,31,32       -> handicraft
                                    + NIC 14 apparel           -> tailoring
                                    + NIC 45-47 trade          -> petty_trade
                                    + NIC 49 transport         -> transport
                                    + NIC 33, 95               -> repair_services
  status 31 (regular salaried)                                 -> salaried
  status 41/42 (public works, incl. MGNREGA)                   -> public_works
  status 51 (casual labour) + NIC 01                           -> agri_labour
                            + NIC 41-43                        -> construction_labour
                            + other                            -> nonfarm_casual
Social group is read ONLY because PLFS records it as asked in the survey; it is used only to filter
to the population an authorised programme serves. It is never inferred from anything else.
"""
import pandas as pd

from ..config import ACTIVITY_IDS, EDUCATION_LEVELS

REQUIRED = {"hhid": "hhid", "person_no": "person_no", "upa_status": "principal_status",
            "upa_nic": "principal_nic", "ups_status": "subsidiary_status", "ups_nic": "subsidiary_nic",
            "general_education": "general_education", "vocational_training": "vocational_training",
            "social_group": "social_group", "state": "state", "district": "district"}
SC_CODE = 2   # PLFS social group code for Scheduled Caste (1=ST, 2=SC, 3=OBC, 9=others)
SELF = {11, 12, 21}
# PLFS general education codes -> project education levels
EDU = {1: "none", 2: "none", 3: "none", 4: "none", 5: "primary", 6: "primary", 7: "middle",
       8: "secondary", 10: "higher_secondary", 11: "graduate", 12: "graduate", 13: "graduate"}


def activity_for(status, nic):
    if pd.isna(status):
        return None
    status = int(status)
    nic = str(int(nic)).zfill(5) if pd.notna(nic) else ""
    n2, n3, n4 = nic[:2], nic[:3], nic[:4]
    if status == 31:
        return "salaried"
    if status in (41, 42):
        return "public_works"
    if status == 51:
        if n2 == "01":
            return "agri_labour"
        if n2 in ("41", "42", "43"):
            return "construction_labour"
        return "nonfarm_casual"
    if status in SELF:
        if n3 in ("011", "012", "013"):
            return "crop_farming"
        if n4 == "0141":
            return "dairy"
        if n3 == "014":
            return "small_livestock"
        if n2 == "02":
            return "forest_produce"
        if n2 == "03":
            return "fishing"
        if n2 == "14":
            return "tailoring"
        if n2 in ("13", "15", "16", "31", "32"):
            return "handicraft"
        if n2 in ("45", "46", "47"):
            return "petty_trade"
        if n2 == "49":
            return "transport"
        if n2 in ("33", "95"):
            return "repair_services"
    return None


def to_households(persons: pd.DataFrame, only_social_group=None):
    p = persons.rename(columns={v: k for k, v in REQUIRED.items() if v in persons.columns})
    if only_social_group is not None:
        p = p[p.social_group == only_social_group]
    p = p.assign(act_main=[activity_for(s, n) for s, n in zip(p.upa_status, p.upa_nic)],
                 act_sub=[activity_for(s, n) for s, n in zip(p.ups_status, p.ups_nic)])
    rows = []
    for hh, g in p.groupby("hhid"):
        acts = set(g.act_main.dropna()) | set(g.act_sub.dropna())
        if not acts:
            continue
        main_counts = g.act_main.value_counts()
        edu = [EDU.get(int(x)) for x in g.general_education.dropna() if int(x) in EDU]
        rec = {"household_id": f"PLFS-{hh}", "data_source": "PLFS",
               "region": str(g.state.iloc[0]), "block": str(g.district.iloc[0]),
               "household_size": len(g), "working_members": int(g.act_main.notna().sum()),
               "female_headed": None, "land_owned_acres": None,
               "head_education": edu[0] if edu else None,
               "highest_education_in_household": max(edu, key=EDUCATION_LEVELS.index) if edu else None,
               "primary_occupation": main_counts.index[0] if len(main_counts) else None,
               "existing_vocational_skill": "unknown",
               "received_vocational_training": bool((g.vocational_training.fillna(0).astype(int).isin([1, 2, 3, 4, 5])).any()),
               "seasonal_migration": None, "mgnrega_days_last_year": None, "income_info_available": False}
        for a in ACTIVITY_IDS:
            n_main = int((g.act_main == a).sum())
            n_sub = int((g.act_sub == a).sum())
            rec[f"act_{a}"] = int(n_main + n_sub > 0)
            # PLFS has no months per activity: principal status ~ majority of year (count 9 months),
            # subsidiary status = at least 30 days (count 2 months). This is an approximation.
            rec[f"months_{a}"] = min(12, 9 * n_main + 2 * n_sub) if n_main + n_sub else 0
            rec[f"income_share_{a}"] = None
        rows.append(rec)
    return pd.DataFrame(rows)

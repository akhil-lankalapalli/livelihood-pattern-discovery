"""Step 3: plain-language group names, activity profiles, gaps and skill-track mapping.

Every name, gap and track below comes from fixed rules applied to the group statistics, so the
output is reproducible and auditable. Rules are in this file and summarised in the README.

Status of a track:
  "Data-supported"      the activity or gap that motivates the track is clearly present in the group
                        (the activity is significantly higher than in other groups and employs >= 10%
                        of its workers, or the gap is measured in the data).
  "Needs expert review" the track also depends on something this data does not show (local job
                        demand, livestock or forest activity, training supply). An officer or expert
                        must check it before use.
Nothing here is final policy.
"""
import json

import numpy as np
import pandas as pd

from config import ACTIVITY_COLS, BROAD, PROCESSED, REPORTS, SHORT

BROAD_LABEL = {"Cultivation": "own-farm cultivation", "Farm labour": "farm wage labour",
               "Household industry": "household industry", "Other work": "non-farm work"}
NAME_LABEL = {"Cultivation": "Cultivation", "Farm labour": "Farm labour",
              "Household industry": "Household industry", "Other work": "Non-farm work"}

SEASONAL_HIGH, SEASONAL_LOW = 0.45, 0.30


def profiles(units, groups, gvr):
    df = units.merge(groups[["unit_id", "group"]], on="unit_id")
    overall = df[ACTIVITY_COLS + ["seasonal_share", "literacy_rate", "female_literacy_rate",
                                  "female_work_participation", "diversity_index"]].median()
    rows = []
    for g, d in df.groupby("group"):
        mix = d[ACTIVITY_COLS].mean()
        mix = mix / mix.sum()
        broad = {b: float(mix[c].sum()) for b, c in BROAD.items()}
        sig = gvr[(gvr.group == g - 1) & gvr.significantly_higher]
        top_states = d.state.value_counts(normalize=True).head(3)
        rows.append(dict(
            group=int(g), units=len(d), share_of_units=len(d) / len(df),
            sc_households=int(d.sc_households.sum()),
            **{c: float(mix[c]) for c in ACTIVITY_COLS},
            **{"broad_" + b: v for b, v in broad.items()},
            seasonal_share=float(d.seasonal_share.median()),
            literacy_rate=float(d.literacy_rate.median()),
            female_literacy_rate=float(d.female_literacy_rate.median()),
            female_work_participation=float(d.female_work_participation.median()),
            diversity_index=float(d.diversity_index.median()),
            significantly_higher=list(sig.activity),
            top_states="; ".join(f"{s} {p:.0%}" for s, p in top_states.items()),
        ))
    return pd.DataFrame(rows), overall


def name_group(p):
    broad = sorted(((b, p["broad_" + b]) for b in BROAD), key=lambda x: -x[1])
    parts = [NAME_LABEL[b] for b, v in broad if v >= 0.20][:2]
    parts = parts[:1] + [x.lower() for x in parts[1:]]
    if broad[0][1] >= 0.60:
        base = f"Mainly {NAME_LABEL[broad[0][0]].lower()}"
    else:
        base = " + ".join(parts) + " mix"
    if p["seasonal_share"] >= SEASONAL_HIGH:
        return base + ", mostly seasonal work"
    if p["seasonal_share"] <= SEASONAL_LOW:
        return base + ", mostly year-round work"
    return base


def summary_line(p):
    broad = sorted(((b, p["broad_" + b]) for b in BROAD), key=lambda x: -x[1])
    a, b = broad[0], broad[1]
    s = (f"{a[1]:.0%} of SC workers here earn from {BROAD_LABEL[a[0]]} and {b[1]:.0%} from "
         f"{BROAD_LABEL[b[0]]}; {p['seasonal_share']:.0%} find work for less than 6 months a year.")
    return s


def gaps(p, overall):
    out = []
    if p["seasonal_share"] >= SEASONAL_HIGH:
        out.append(f"Under-employment: {p['seasonal_share']:.0%} of workers are seasonal (< 6 months), "
                   f"vs {overall['seasonal_share']:.0%} across all blocks.")
    if p["broad_Farm labour"] >= 0.5:
        out.append(f"Heavy reliance on farm wage labour ({p['broad_Farm labour']:.0%} of workers), which is "
                   "typically low-paid (wage levels are not in this data).")
    if p["literacy_rate"] < overall["literacy_rate"] - 0.03:
        out.append(f"Literacy {p['literacy_rate']:.0%}, below the all-block median of "
                   f"{overall['literacy_rate']:.0%}: courses need low entry requirements.")
    if p["female_work_participation"] < overall["female_work_participation"] - 0.03:
        out.append(f"Only {p['female_work_participation']:.0%} of SC women are in paid work "
                   f"(median {overall['female_work_participation']:.0%}).")
    if p["broad_Cultivation"] >= 0.25:
        out.append(f"{p['broad_Cultivation']:.0%} cultivate their own land, but farm size, irrigation "
                   "and crop income are not in this data.")
    if not out:
        out.append("No clear gap in this data; check local demand before choosing courses.")
    return out


def _sig(p, *acts):
    return any(a in p["significantly_higher"] for a in acts)


def tracks(p, overall):
    """Return list of (track, why, status)."""
    T = []
    DS, NR = "Data-supported", "Needs expert review"
    fl, cl = p["broad_Farm labour"], p["broad_Cultivation"]
    ow, hi = p["broad_Other work"], p["broad_Household industry"]
    seasonal = p["seasonal_share"] >= SEASONAL_HIGH

    if seasonal and _sig(p, "seasonal_farm_labour"):
        T.append(("Short off-season courses (4-8 weeks) timed to the lean farm season, "
                  "with Recognition of Prior Learning (RPL)",
                  f"{p['seasonal_share']:.0%} of workers are seasonal, so courses must fit idle months "
                  "and not cost a working season.", DS))
        T.append(("Construction trades: assistant mason, bar-bender, electrician / plumber helper",
                  "Construction is the most common non-farm option for seasonal farm workers; "
                  "local and migrant demand must be confirmed.", NR))
    if fl >= 0.5 and _sig(p, "main_farm_labour", "seasonal_farm_labour"):
        T.append(("Farm machinery operation and maintenance (tractor, harvester, pump)",
                  f"{fl:.0%} already work on farms; mechanisation skills raise earnings within the "
                  "work they know.", DS))
    if fl >= 0.5 and not seasonal:
        T.append(("Dairy, goat and poultry rearing as a second income",
                  "Year-round farm workers have little time to retrain; livestock adds income at home. "
                  "Livestock is not separated in this data.", NR))
    if cl >= 0.25 and _sig(p, "main_cultivation", "seasonal_cultivation"):
        T.append(("Improved cultivation: organic grower, micro-irrigation technician, "
                  "seed and nursery work (Agriculture Skill Council tracks)",
                  f"Own-farm cultivation is {cl:.0%} of work here, well above other groups; "
                  "productivity skills apply directly.", DS))
        T.append(("Farmer producer groups, post-harvest handling and market linkage",
                  "Many small cultivators; collective selling helps, but land size and crops "
                  "are not in this data.", NR))
    if ow >= 0.35 and _sig(p, "main_other_work"):
        T.append(("Non-farm service trades: electrician, electronics / mobile repair, "
                  "driving and logistics, retail sales",
                  f"{ow:.0%} already do non-farm work; these trades build on it. "
                  "Which trades are in demand locally must be checked.", NR))
        T.append(("Entrepreneurship and micro-enterprise support (income-generating assets "
                  "under PM-AJAY grant-in-aid)",
                  "A larger non-farm share and higher literacy suggest readiness for self-employment; "
                  "the credit and market data needed to confirm this is missing.", NR))
    if hi >= 0.10 and _sig(p, "main_household_industry", "seasonal_household_industry"):
        T.append(("Artisan skill upgrading, design and online selling",
                  f"Household industry is {hi:.0%} of work here.", DS))
    elif _sig(p, "main_household_industry", "seasonal_household_industry"):
        T.append(("Craft and home-based production skills (tailoring, food processing) through SHGs",
                  f"Household industry is higher than in other groups, but small ({hi:.0%}).", NR))
    if p["literacy_rate"] < overall["literacy_rate"] - 0.03:
        T.append(("Foundational literacy, numeracy and digital literacy bundled with every course",
                  f"Literacy is {p['literacy_rate']:.0%}, below the median; without this, trainees "
                  "drop out of certificate courses.", DS))
    if p["female_work_participation"] < overall["female_work_participation"] - 0.03:
        T.append(("Women-focused courses close to home (tailoring, food processing, "
                  "beauty and wellness, care work)",
                  "Few SC women are in paid work here; why (norms, care duties, no jobs) "
                  "is not in the data.", NR))
    if not T:
        T.append(("General employability and digital skills", "No activity stands out.", NR))
    return T


def main():
    units = pd.read_csv(PROCESSED / "units.csv")
    groups = pd.read_csv(PROCESSED / "units_with_groups.csv")
    gvr = pd.read_csv(REPORTS / "group_vs_rest.csv")
    prof, overall = profiles(units, groups, gvr)

    plan_rows, out = [], []
    for _, p in prof.iterrows():
        p = p.to_dict()
        p["name"] = name_group(p)
        p["summary"] = summary_line(p)
        p["gaps"] = gaps(p, overall)
        p["tracks"] = [dict(track=t, why=w, status=s) for t, w, s in tracks(p, overall)]
        broad = sorted(((b, p["broad_" + b]) for b in BROAD), key=lambda x: -x[1])
        p["main_activities"] = ", ".join(f"{NAME_LABEL[b]} {v:.0%}" for b, v in broad if v >= 0.10)
        p["significantly_higher_labels"] = [SHORT[a] for a in p["significantly_higher"]]
        out.append(p)
        for t in p["tracks"]:
            plan_rows.append(dict(group=p["group"], group_name=p["name"], units=p["units"],
                                  sc_households=p["sc_households"], main_activities=p["main_activities"],
                                  skill_track=t["track"], why=t["why"], status=t["status"]))
    names = [p["name"] for p in out]
    assert len(set(names)) == len(names), f"group names must be unique: {names}"

    (REPORTS / "groups.json").write_text(json.dumps(out, indent=2, default=float))
    pd.DataFrame(plan_rows).to_csv(REPORTS / "skilling_plan.csv", index=False)
    keep = ["group", "name", "units", "share_of_units", "sc_households", "main_activities"] + ACTIVITY_COLS + [
        "seasonal_share", "literacy_rate", "female_literacy_rate", "female_work_participation",
        "diversity_index", "top_states", "summary"]
    pd.DataFrame(out)[keep].to_csv(REPORTS / "group_profiles.csv", index=False)
    for p in out:
        print(f"\nGroup {p['group']}: {p['name']}  ({p['units']} units, {p['sc_households']:,} SC households)")
        print(" ", p["summary"])
        print("  higher:", p["significantly_higher_labels"], "| states:", p["top_states"])
        for gp in p["gaps"]:
            print("  gap:", gp)
        for t in p["tracks"]:
            print(f"  [{t['status']}] {t['track']}")


if __name__ == "__main__":
    main()

"""End-to-end experiment: data -> preprocessing -> features -> baseline -> clustering -> validation
-> profiling -> NSQF recommendations. Writes a self-contained artifact folder.

python -m livelihood.pipeline                 (from backend/, ~5-10 min)
python -m livelihood.pipeline --quick         (fewer resamples, for tests / development)

Model selection rule (applied mechanically):
 1. For each k-based method, k in 3..8 (cap set in advance for planning usability) must first be
    stable: bootstrap ARI >= 0.85 and every group's cluster-wise Jaccard >= 0.75 (Hennig 2007),
    smallest group >= 2%. Among stable k, the one with the highest native silhouette is used. Why not the indices alone: on this data silhouette, DB and CH keep
    improving as k grows, because households sharing an exact activity combination form tight
    clumps; index-only selection therefore always picks the largest k (over-splitting).
    The indices are still reported for every k (k_scan.csv).
 2. Candidates must have noise <= 10% (every household needs a plan) and bootstrap ARI >= 0.75.
 3. Among those, the final model has the best rank-average of: common-space silhouette, DB, CH,
    activity separation (Cramer's V), and bootstrap ARI.
"""
import argparse
import hashlib
import json
import pickle
import time

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.feature_selection import mutual_info_classif
from sklearn.metrics import adjusted_rand_score

from . import baseline, features
from .clustering import DENSITY_METHODS, K_METHODS, METHOD_INFO, fit, jaccard_matrix
from .config import ACTIVITY_IDS, ARTIFACTS, DEMO_DIR, PIPELINE_VERSION, SEED
from .evaluation import diversity_by_group, information, internal, stability
from .preprocessing import validate
from .profiling import profile_groups
from .recommender import for_group, training_plan

K_RANGE = range(3, 9)   # a-priori cap: planners cannot act on more than ~8 groups
MIN_GROUP_PCT, MAX_NOISE_PCT, MIN_BOOT_ARI = 2.0, 10.0, 0.75
K_STABLE_ARI, K_STABLE_CW = 0.85, 0.75


def _rank_avg(df, cols_high, cols_low):
    r = sum(df[c].rank(ascending=False) for c in cols_high) + sum(df[c].rank(ascending=True) for c in cols_low)
    return r / (len(cols_high) + len(cols_low))


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, float) and np.isnan(o):
        return None
    if isinstance(o, np.ndarray):
        return jsonable(o.tolist())
    return o


def run(raw_path=DEMO_DIR / "households_SYNTHETIC_DEMO.csv", out=ARTIFACTS / "latest", quick=False):
    t0 = time.time()
    log = lambda *a: print(f"[{time.time() - t0:6.1f}s]", *a, flush=True)
    raw = pd.read_csv(raw_path)
    df, dq = validate(raw)
    source = dq["data_sources"][0]
    log("validated", dq["rows_out"], "households from", source)

    F = features.build(df)
    data = {"reps": F["reps"], "share": F["share"], "share_basis": F["share_basis"], "context": F["context"],
            "jaccard": jaccard_matrix(F["reps"]["binary"]),
            "gower": features.gower_matrix(F["reps"]["binary"], F["context"])}
    n_act = df.n_activities.to_numpy()

    # ---------------- baseline ----------------
    b_codes, b_names, b_order = baseline.baseline_labels(df)
    base = {"internal": internal(b_codes, data, "euclidean"), "information": information(b_codes, data),
            "groups": pd.Series(b_names).value_counts().to_dict(),
            "stability": {"bootstrap_ari_mean": 1.0, "seed_ari_mean": 1.0,
                          "note": "Rule-based: resampling cannot change it (1.0 by construction, not a merit)."}}
    log("baseline done")

    # ---------------- k scan: indices + stability for every k ----------------
    scan = []
    sb = 4 if quick else 10
    for meth in K_METHODS:
        expensive = meth in ("kmodes", "kprototypes")
        for k in K_RANGE:
            lab, _ = fit(meth, data, k)
            row = {"method": meth, "k": k, **internal(lab, data, METHOD_INFO[meth][2])}
            st = stability(meth, k, data, lab, n_boot=max(3, sb // 2) if expensive else sb,
                           n_seeds=1, sizes=(), n_sub=0)
            row["bootstrap_ari_scan"] = st["bootstrap_ari_mean"]
            cw = list(st["clusterwise_jaccard"].values())
            row["min_clusterwise_jaccard_scan"] = float(min(cw)) if cw else np.nan
            scan.append(row)
        log("scanned", meth)
    for meth in DENSITY_METHODS:
        lab, _ = fit(meth, data)
        scan.append({"method": meth, "k": None, **internal(lab, data, "euclidean")})
    scan = pd.DataFrame(scan)
    configs = []
    for meth in K_METHODS:
        s = scan[(scan.method == meth) & (scan.min_group_pct >= MIN_GROUP_PCT)].sort_values("k")
        ok = s[(s.bootstrap_ari_scan >= K_STABLE_ARI) & (s.min_clusterwise_jaccard_scan >= K_STABLE_CW)]
        if len(ok):
            best_k = ok.sort_values("silhouette_native", ascending=False).iloc[0]
            configs.append((meth, int(best_k.k), "best silhouette among stable k"))
        else:
            s = s if len(s) else scan[scan.method == meth]
            configs.append((meth, int(s.sort_values("bootstrap_ari_scan", ascending=False).iloc[0].k),
                            "no k met the stability rule; most stable k shown"))
    configs += [(m, None, "density-based: chooses its own number of groups") for m in DENSITY_METHODS]

    # ---------------- candidate evaluation ----------------
    nb, ns = (8, 5) if quick else (30, 20)
    cands, labels_of = [], {}
    for meth, k, k_note in configs:
        lab, _ = fit(meth, data, k)
        labels_of[(meth, k)] = lab
        row = {"method": meth, "method_label": METHOD_INFO[meth][0], "representation": METHOD_INFO[meth][1],
               "distance": METHOD_INFO[meth][2], "k": k, "k_choice": k_note, **internal(lab, data, METHOD_INFO[meth][2]),
               **{k2: v for k2, v in information(lab, data).items() if k2 != "per_activity_cramers_v"}}
        expensive = meth in ("kprototypes", "kmodes")
        st = stability(meth, k, data, lab, n_boot=max(5, nb // 3) if expensive else nb,
                       n_seeds=max(3, ns // 4) if expensive else ns, n_sub=3 if (quick or expensive) else 8)
        row.update({kk: v for kk, v in st.items() if kk != "clusterwise_jaccard"})
        row["clusterwise_jaccard"] = st["clusterwise_jaccard"]
        cands.append(row)
        log("evaluated", meth, k, f"sil={row['silhouette_common']:.3f} boot={row['bootstrap_ari_mean']:.2f}")
    cand = pd.DataFrame(cands)
    cand["admissible"] = (cand.noise_pct <= MAX_NOISE_PCT) & (cand.bootstrap_ari_mean >= MIN_BOOT_ARI) & (
        cand.min_group_pct >= MIN_GROUP_PCT)
    adm = cand[cand.admissible].copy()
    if adm.empty:
        adm = cand[cand.noise_pct <= MAX_NOISE_PCT].copy()
    adm["rank_final"] = _rank_avg(adm, ["silhouette_common", "calinski_harabasz", "activity_separation_cramers_v",
                                        "bootstrap_ari_mean"], ["davies_bouldin"])
    cand = cand.merge(adm[["method", "rank_final"]], on="method", how="left")
    best = adm.sort_values("rank_final").iloc[0]
    meth, k = best.method, int(best.k)
    lab = labels_of[(meth, k)]
    # relabel by size so group 0 is the largest
    order = {g: i for i, g in enumerate(pd.Series(lab[lab >= 0]).value_counts().index)}
    lab = np.array([order.get(g, -1) for g in lab])
    log("chosen", meth, k)

    # ---------------- confidence & atypical households ----------------
    X = data["reps"]["hellinger_share"]
    cents = np.vstack([X[lab == g].mean(0) for g in range(k)])
    d = np.sqrt(((X[:, None, :] - cents[None]) ** 2).sum(-1))
    ds = np.sort(d, 1)
    margin = 1 - ds[:, 0] / np.maximum(ds[:, 1], 1e-9)      # 0 = on a border, 1 = at its centroid
    own = d[np.arange(len(lab)), lab]
    atypical = np.zeros(len(lab), bool)
    for g in range(k):
        m = lab == g
        q1, q3 = np.quantile(own[m], [.25, .75])
        atypical[m] = own[m] > q3 + 1.5 * (q3 - q1)
    log("atypical households (Tukey rule on distance to own centroid):", int(atypical.sum()))

    # ---------------- robustness: preprocessing & representation changes ----------------
    robust = {}
    for rep in ("raw_share", "months_share", "threshold5"):
        alt = dict(data, reps=dict(data["reps"], hellinger_share=data["reps"][rep]))
        robust[f"preprocessing: {rep}"] = float(adjusted_rand_score(lab, fit(meth, alt, k)[0]))
    for (m2, k2), l2 in labels_of.items():
        if m2 != meth:
            robust[f"other method: {METHOD_INFO[m2][0]}"] = float(adjusted_rand_score(lab, l2))

    # ---------------- feature importance (explanation only) ----------------
    cv = information(lab, data)["per_activity_cramers_v"]
    mi = mutual_info_classif(F["share"], lab, random_state=SEED)
    importance = sorted([{"feature": a, "cramers_v": cv[a], "mutual_information": float(v)}
                         for a, v in zip(ACTIVITY_IDS, mi)], key=lambda r: -r["cramers_v"])
    ctx = F["context"].copy()
    ctx_eta = {}
    for c in ctx.columns:
        x = ctx[c]
        ok = x.notna().to_numpy()
        grand = x[ok].mean()
        ss_b = sum(((x[ok & (lab == g)].mean() - grand) ** 2) * (ok & (lab == g)).sum() for g in range(k))
        ss_t = ((x[ok] - grand) ** 2).sum()
        ctx_eta[c] = float(ss_b / ss_t) if ss_t else 0.0

    # ---------------- projections (exploratory only) ----------------
    pca = PCA(n_components=2, random_state=SEED).fit(X)
    xy_pca = pca.transform(X)
    try:
        import umap
        xy_umap = umap.UMAP(n_neighbors=30, min_dist=0.2, random_state=SEED).fit_transform(X)
    except Exception as e:  # UMAP is optional
        log("UMAP unavailable:", e)
        xy_umap = None

    # ---------------- profiles & recommendations ----------------
    final_stab = stability(meth, k, data, lab, n_boot=nb, n_seeds=ns, n_sub=3 if quick else 8)
    profiles = profile_groups(df, lab, data, atypical, margin, final_stab["clusterwise_jaccard"])
    div = diversity_by_group(lab, data, n_act)
    for p in profiles:
        p.update(div[p["group"]])
    recs = [for_group(p) for p in profiles]
    plan = training_plan(recs)

    # ---------------- comparison with baseline ----------------
    final_internal = internal(lab, data, METHOD_INFO[meth][2])
    final_info = information(lab, data)
    crosstab = pd.crosstab(pd.Series(b_names, name="baseline"), pd.Series(lab, name="group"))
    comparison = {"baseline": base, "model": {"internal": final_internal, "information": final_info,
                                              "stability": {k2: v for k2, v in final_stab.items()}},
                  "crosstab_baseline_by_group": {r: crosstab.loc[r].to_dict() for r in crosstab.index}}

    # ---------------- write artifacts ----------------
    out.mkdir(parents=True, exist_ok=True)
    hh = df[["household_id", "data_source", "region", "block", "primary_occupation", "n_activities",
             "head_education", "highest_education_in_household"]].copy()
    hh["baseline_group"] = b_names
    hh["group"] = lab
    hh["assignment_margin"] = margin.round(4)
    hh["atypical"] = atypical
    hh["share_basis"] = F["share_basis"]
    hh["pca_x"], hh["pca_y"] = xy_pca[:, 0], xy_pca[:, 1]
    if xy_umap is not None:
        hh["umap_x"], hh["umap_y"] = xy_umap[:, 0], xy_umap[:, 1]
    for j, a in enumerate(ACTIVITY_IDS):
        hh[f"act_{a}"] = df[f"act_{a}"].to_numpy()
        hh[f"share_{a}"] = F["share"][:, j].round(4)
    hh.to_csv(out / "households_assigned.csv", index=False)
    scan.to_csv(out / "k_scan.csv", index=False)
    cand.drop(columns=["clusterwise_jaccard"]).to_csv(out / "method_comparison.csv", index=False)

    B = data["reps"]["binary"]
    cooc = (B.T @ B).astype(int)
    model = {"method": meth, "method_label": METHOD_INFO[meth][0], "k": k, "centroids_hellinger": cents,
             "activity_ids": ACTIVITY_IDS, "representation": "hellinger effort share",
             "assign_rule": "nearest centroid in Hellinger effort-share space",
             "atypical_threshold_by_group": {g: float(np.quantile(own[lab == g], .75) + 1.5 * np.subtract(
                 *np.quantile(own[lab == g], [.75, .25]))) for g in range(k)}}
    with open(out / "model.pkl", "wb") as f:
        pickle.dump(model, f)
    meta = {
        "pipeline_version": PIPELINE_VERSION, "seed": SEED, "data_source": source,
        "data_file": str(raw_path.name), "data_sha256": hashlib.sha256(raw_path.read_bytes()).hexdigest(),
        "run_seconds": round(time.time() - t0, 1), "quick": quick,
        "selection_rule": __doc__.split("Model selection rule")[1].strip(),
        "thresholds": {"min_group_pct": MIN_GROUP_PCT, "max_noise_pct": MAX_NOISE_PCT, "min_bootstrap_ari": MIN_BOOT_ARI},
    }
    results = {
        "meta": meta, "data_quality": dq,
        "share_basis_counts": pd.Series(F["share_basis"]).value_counts().to_dict(),
        "chosen": {"method": meth, "method_label": METHOD_INFO[meth][0], "k": k,
                   "why": ("Best rank-average of common-space silhouette, Davies-Bouldin, Calinski-Harabasz, "
                           "activity separation and bootstrap stability among admissible candidates "
                           f"(noise <= {MAX_NOISE_PCT}%, bootstrap ARI >= {MIN_BOOT_ARI}, smallest group >= {MIN_GROUP_PCT}%).")},
        "comparison": comparison, "robustness_ari": robust,
        "feature_importance": importance, "context_eta_squared": ctx_eta,
        "atypical_households": int(atypical.sum()),
        "pca_explained_variance": pca.explained_variance_ratio_.tolist(),
        "cooccurrence": {"activities": ACTIVITY_IDS, "matrix": cooc.tolist()},
        "profiles": profiles, "recommendations": recs, "training_plan": plan,
    }
    results["method_table"] = cand.drop(columns=["clusterwise_jaccard"]).replace({np.nan: None}).to_dict("records")
    (out / "results.json").write_text(json.dumps(jsonable(results), indent=1), encoding="utf-8")
    log("done ->", out)
    return results


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    run(quick=a.quick)

"""Step 2: baseline + unsupervised clustering of the SC activity mix, with evaluation.

Outputs (all reproducible with config.SEED):
  reports/k_selection.csv          scores for every method x k
  reports/method_comparison.csv    baseline vs best config of each method, every metric
  reports/activity_separation.csv  Kruskal-Wallis + per-group effect sizes
  reports/metrics.json             headline numbers + chosen model
  data/processed/units_with_groups.csv
  models/cluster_model.pkl
"""
import json
import pickle
import warnings

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.cluster import HDBSCAN, AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import (adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score,
                             silhouette_score)
from sklearn.mixture import GaussianMixture

from config import ACTIVITY_COLS, BROAD, FINAL_K, MODELS, PROCESSED, REPORTS, SEED

warnings.filterwarnings("ignore", category=FutureWarning)
K_RANGE = range(3, 10)
MIN_GROUP_SHARE = 0.03      # a group smaller than 3% of units is too small to plan for
N_BOOT = 50
N_SEEDS = 30


def features(df):
    """Hellinger transform of the 8-share activity mix (see data_notes.md)."""
    return np.sqrt(df[ACTIVITY_COLS].to_numpy())


def baseline_labels(df):
    """Mandatory baseline: group by primary occupation (largest broad activity) only."""
    broad = pd.DataFrame({k: df[v].sum(axis=1) for k, v in BROAD.items()})
    names = broad.idxmax(axis=1)
    order = list(BROAD)
    return names.map({n: i for i, n in enumerate(order)}).to_numpy(), names


# ---------- model factories ----------
def fit_predict(method, X, k, seed=SEED):
    if method == "K-Means":
        m = KMeans(n_clusters=k, n_init=20, random_state=seed).fit(X)
        return m, m.labels_
    if method == "Gaussian Mixture":
        m = GaussianMixture(n_components=k, covariance_type="full", n_init=5,
                            reg_covar=1e-4, random_state=seed).fit(X)
        return m, m.predict(X)
    if method == "Hierarchical (Ward)":
        m = AgglomerativeClustering(n_clusters=k, linkage="ward").fit(X)
        return m, m.labels_
    raise ValueError(method)


def assign(method, model, X_fit, labels_fit, X_all):
    """Assign every unit to a group found on a (bootstrap) sample."""
    if method in ("K-Means", "Gaussian Mixture"):
        return model.predict(X_all)
    # Ward has no predict: use nearest group centroid.
    cents = np.vstack([X_fit[labels_fit == c].mean(axis=0) for c in np.unique(labels_fit)])
    return np.argmin(((X_all[:, None, :] - cents[None]) ** 2).sum(-1), axis=1)


def scores(X, labels):
    mask = labels >= 0
    X, labels = X[mask], labels[mask]
    if len(np.unique(labels)) < 2:
        return dict(silhouette=np.nan, davies_bouldin=np.nan, calinski_harabasz=np.nan)
    return dict(silhouette=silhouette_score(X, labels),
                davies_bouldin=davies_bouldin_score(X, labels),
                calinski_harabasz=calinski_harabasz_score(X, labels))


def separation(df, labels):
    """Kruskal-Wallis per activity across groups, with epsilon-squared effect size."""
    rows = []
    mask = labels >= 0
    lab = labels[mask]
    k = len(np.unique(lab))
    n = mask.sum()
    for col in ACTIVITY_COLS:
        v = df[col].to_numpy()[mask]
        H, p = stats.kruskal(*[v[lab == c] for c in np.unique(lab)])
        rows.append(dict(activity=col, H=H, p=p, epsilon_sq=max(0.0, (H - k + 1) / (n - k))))
    return pd.DataFrame(rows)


def group_vs_rest(df, labels, alpha=0.01, min_effect=0.3):
    """For each group and activity: is this activity higher than in all other groups combined?

    Mann-Whitney U (one-sided), Holm-corrected, effect = rank-biserial correlation.
    """
    rows = []
    for g in np.unique(labels[labels >= 0]):
        for col in ACTIVITY_COLS:
            a = df.loc[labels == g, col].to_numpy()
            b = df.loc[(labels != g) & (labels >= 0), col].to_numpy()
            u, p = stats.mannwhitneyu(a, b, alternative="greater")
            rows.append(dict(group=int(g), activity=col, median_group=np.median(a),
                             median_rest=np.median(b), rank_biserial=2 * u / (len(a) * len(b)) - 1, p=p))
    out = pd.DataFrame(rows)
    # Holm correction over all tests
    order = np.argsort(out.p.to_numpy())
    m = len(out)
    adj = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, min(1.0, (m - rank) * out.p.iloc[idx]))
        adj[idx] = running
    out["p_holm"] = adj
    out["significantly_higher"] = (out.p_holm < alpha) & (out.rank_biserial >= min_effect)
    return out


def stability(method, X, k, ref_labels):
    rng = np.random.default_rng(SEED)
    n = len(X)
    boot_labels, boot_ari = [], []
    for b in range(N_BOOT):
        idx = rng.choice(n, n, replace=True)
        m, lab = fit_predict(method, X[idx], k, seed=SEED + b)
        full = assign(method, m, X[idx], lab, X)
        boot_labels.append(full)
        boot_ari.append(adjusted_rand_score(ref_labels, full))
    pair = [adjusted_rand_score(boot_labels[i], boot_labels[j])
            for i in range(N_BOOT) for j in range(i + 1, N_BOOT)]
    if method == "Hierarchical (Ward)":
        seed_ari = [1.0]  # Ward is deterministic: seeds do not change it
    else:
        seed_ari = [adjusted_rand_score(ref_labels, fit_predict(method, X, k, seed=s)[1])
                    for s in range(1000, 1000 + N_SEEDS)]
    return dict(boot_ari_vs_full_mean=float(np.mean(boot_ari)),
                boot_ari_vs_full_p05=float(np.percentile(boot_ari, 5)),
                boot_pairwise_ari_mean=float(np.mean(pair)),
                seed_ari_mean=float(np.mean(seed_ari)), seed_ari_min=float(np.min(seed_ari)))


def relabel_by_size(labels):
    """Group 1 = largest group, so numbering is stable and readable."""
    vals, counts = np.unique(labels[labels >= 0], return_counts=True)
    order = vals[np.argsort(-counts)]
    mp = {old: new for new, old in enumerate(order)}
    return np.array([mp.get(x, -1) for x in labels])


def main():
    df = pd.read_csv(PROCESSED / "units.csv", dtype={"state_code": str, "district_code": str,
                                                      "subdistrict_code": str})
    X = features(df)
    n = len(X)

    # ---------- baseline ----------
    base, base_names = baseline_labels(df)
    base_scores = scores(X, base)
    base_sep = separation(df, base)
    print("Baseline groups:", base_names.value_counts().to_dict())
    print("Baseline scores:", {k: round(v, 3) for k, v in base_scores.items()})

    # ---------- k selection ----------
    rows = []
    for method in ["K-Means", "Gaussian Mixture", "Hierarchical (Ward)"]:
        for k in K_RANGE:
            _, lab = fit_predict(method, X, k)
            s = scores(X, lab)
            sizes = np.bincount(lab, minlength=k)
            rows.append(dict(method=method, k=k, **s, min_group_share=sizes.min() / n))
            print(f"{method:20s} k={k} sil={s['silhouette']:.3f} DB={s['davies_bouldin']:.3f} "
                  f"CH={s['calinski_harabasz']:.0f} min={sizes.min() / n:.3f}")
    ks = pd.DataFrame(rows)
    ok = ks.min_group_share >= MIN_GROUP_SHARE
    # Rank-average of the three indices, computed only among admissible configurations.
    ks["rank_score"] = np.nan
    ks.loc[ok, "rank_score"] = (ks.loc[ok, "silhouette"].rank(ascending=False)
                                + ks.loc[ok, "davies_bouldin"].rank(ascending=True)
                                + ks.loc[ok, "calinski_harabasz"].rank(ascending=False)) / 3
    ks["admissible"] = ok

    # HDBSCAN (density-based, chooses its own number of groups, can leave units as "noise")
    hdb_rows = []
    for mcs in [20, 40, 60, 100]:
        lab = HDBSCAN(min_cluster_size=mcs, min_samples=10).fit_predict(X)
        k = len(set(lab) - {-1})
        s = scores(X, lab)
        hdb_rows.append(dict(method="HDBSCAN", k=k, min_cluster_size=mcs, **s,
                             noise_share=float((lab == -1).mean())))
        print(f"HDBSCAN mcs={mcs} k={k} noise={(lab == -1).mean():.2f} sil={s['silhouette']:.3f}")
    hdb = pd.DataFrame(hdb_rows)
    ks = pd.concat([ks, hdb], ignore_index=True)
    REPORTS.mkdir(exist_ok=True)
    ks.to_csv(REPORTS / "k_selection.csv", index=False)

    # Configurations to compare in depth: each method's best k by the indices, plus each method at
    # FINAL_K (so all methods are compared at the same number of groups as the chosen model).
    adm = ks[ks.admissible == True]
    best_per = adm.sort_values(["rank_score", "silhouette"], ascending=[True, False]).groupby("method").head(1)
    best_per = best_per.assign(selected_by="best index rank")
    if FINAL_K is not None:
        at_k = adm[adm.k == FINAL_K].assign(selected_by=f"fixed k={FINAL_K}")
        best_per = pd.concat([at_k, best_per[~best_per.k.eq(FINAL_K)]], ignore_index=True)
    comp_rows = [dict(method="Baseline: primary occupation", k=int(len(np.unique(base))), **base_scores,
                      mean_activity_epsilon_sq=float(base_sep.epsilon_sq.mean()),
                      boot_ari_vs_full_mean=1.0, boot_pairwise_ari_mean=1.0, seed_ari_mean=1.0,
                      min_group_share=float(np.bincount(base).min() / n), noise_share=0.0,
                      note="Rule-based, so resampling cannot change it (stability 1.0 by construction).")]
    fitted = {}
    for _, r in best_per.iterrows():
        method, k = r.method, int(r.k)
        m, lab = fit_predict(method, X, k)
        st = stability(method, X, k, lab)
        sep = separation(df, lab)
        fitted[(method, k)] = (m, lab)
        comp_rows.append(dict(method=method, k=k, silhouette=r.silhouette, davies_bouldin=r.davies_bouldin,
                              calinski_harabasz=r.calinski_harabasz,
                              mean_activity_epsilon_sq=float(sep.epsilon_sq.mean()),
                              min_group_share=r.min_group_share, noise_share=0.0, **st,
                              rank_score=r.rank_score, note=r.selected_by))
        print(method, k, {kk: round(v, 3) for kk, v in st.items()})
    # HDBSCAN setting with the least noise (that still finds 2+ groups) for the comparison table
    hb = hdb[hdb.k >= 2].sort_values(["noise_share", "silhouette"], ascending=[True, False])
    if len(hb):
        h = hb.iloc[0]
        lab = HDBSCAN(min_cluster_size=int(h.min_cluster_size), min_samples=10).fit_predict(X)
        sep = separation(df, lab)
        comp_rows.append(dict(method="HDBSCAN", k=int(h.k), silhouette=h.silhouette,
                              davies_bouldin=h.davies_bouldin, calinski_harabasz=h.calinski_harabasz,
                              mean_activity_epsilon_sq=float(sep.epsilon_sq.mean()),
                              noise_share=h.noise_share, boot_ari_vs_full_mean=np.nan,
                              boot_pairwise_ari_mean=np.nan, seed_ari_mean=np.nan,
                              note=f"Scores on non-noise units only; {h.noise_share:.0%} left unassigned."))
    comp = pd.DataFrame(comp_rows)

    # ---------- choose final model ----------
    # Rule: among the three centroid-type methods, best rank-average of the three indices, but it
    # must be stable (bootstrap ARI >= 0.75). HDBSCAN is excluded as final because it leaves units
    # unassigned, and every block needs a plan.
    cand = comp[comp.method.isin({m for m, _ in fitted})].copy()
    if FINAL_K is not None:
        cand = cand[cand.k == FINAL_K]
    stable = cand[cand.boot_ari_vs_full_mean >= 0.75]
    pick = (stable if len(stable) else cand).sort_values("rank_score").iloc[0]
    chosen, k = pick.method, int(pick.k)
    model, labels = fitted[(chosen, k)]
    labels = relabel_by_size(labels)
    comp["chosen"] = (comp.method == chosen) & (comp.k == k)
    comp.to_csv(REPORTS / "method_comparison.csv", index=False)
    print("\nChosen:", chosen, "k =", k)

    # ---------- separation detail for chosen + baseline ----------
    sep_model = separation(df, labels).assign(grouping="model")
    sep_base = base_sep.assign(grouping="baseline")
    gvr = group_vs_rest(df, labels)
    pd.concat([sep_model, sep_base]).to_csv(REPORTS / "activity_separation.csv", index=False)
    gvr.to_csv(REPORTS / "group_vs_rest.csv", index=False)

    # ---------- outputs ----------
    pca = PCA(n_components=2, random_state=SEED).fit(X)
    xy = pca.transform(X)
    out = df[["unit_id", "state_code", "state", "district_code", "subdistrict_code", "sc_households"]].copy()
    out["group"] = labels + 1
    out["baseline_group"] = base_names.values
    out["pc1"], out["pc2"] = xy[:, 0], xy[:, 1]
    out.to_csv(PROCESSED / "units_with_groups.csv", index=False)

    MODELS.mkdir(exist_ok=True)
    with open(MODELS / "cluster_model.pkl", "wb") as f:
        pickle.dump({"method": chosen, "k": k, "model": model, "features": ACTIVITY_COLS,
                     "transform": "sqrt (Hellinger)", "seed": SEED,
                     "pca_explained": pca.explained_variance_ratio_.tolist()}, f)

    chosen_row = comp[comp.chosen].iloc[0]
    base_row = comp.iloc[0]
    metrics = {
        "n_units": n, "n_sc_households": int(df.sc_households.sum()),
        "chosen_method": chosen, "k": k,
        "silhouette": float(chosen_row.silhouette), "baseline_silhouette": float(base_row.silhouette),
        "davies_bouldin": float(chosen_row.davies_bouldin),
        "baseline_davies_bouldin": float(base_row.davies_bouldin),
        "calinski_harabasz": float(chosen_row.calinski_harabasz),
        "baseline_calinski_harabasz": float(base_row.calinski_harabasz),
        "mean_activity_epsilon_sq": float(chosen_row.mean_activity_epsilon_sq),
        "baseline_mean_activity_epsilon_sq": float(base_row.mean_activity_epsilon_sq),
        "bootstrap_ari": float(chosen_row.boot_ari_vs_full_mean),
        "bootstrap_ari_p05": float(chosen_row.boot_ari_vs_full_p05),
        "bootstrap_pairwise_ari": float(chosen_row.boot_pairwise_ari_mean),
        "seed_ari_mean": float(chosen_row.seed_ari_mean), "seed_ari_min": float(chosen_row.seed_ari_min),
        "n_bootstrap": N_BOOT, "n_seeds": N_SEEDS, "seed": SEED,
        "pca_explained_variance": pca.explained_variance_ratio_.tolist(),
        "baseline_group_sizes": base_names.value_counts().to_dict(),
        "ari_model_vs_baseline": float(adjusted_rand_score(base, labels)),
    }
    (REPORTS / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()

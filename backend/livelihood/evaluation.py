"""Scientific validation of a grouping. Nothing here is estimated by hand: every number is computed.

Metric validity notes (also shown in the UI):
- Silhouette is computed in each method's own distance ("native") AND in one common space
  (Hellinger effort share), so methods using different distances can be compared fairly.
- Davies-Bouldin and Calinski-Harabasz assume Euclidean centroids, so they are only reported
  in the common Hellinger space.
- Noise (-1) is excluded from internal metrics and reported separately as noise %.
"""
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import (adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score,
                             normalized_mutual_info_score, silhouette_score)

from .clustering import fit
from .config import ACTIVITY_IDS, SEED


def _valid(labels):
    m = labels >= 0
    return m, len(np.unique(labels[m]))


def internal(labels, data, native_metric):
    m, k = _valid(labels)
    X = data["reps"]["hellinger_share"]
    out = {"n_groups": int(k), "noise_pct": float(100 * (1 - m.mean()))}
    sizes = np.bincount(labels[m]) if k else np.array([])
    out["min_group_pct"] = float(100 * sizes[sizes > 0].min() / len(labels)) if k else 0.0
    out["max_group_pct"] = float(100 * sizes.max() / len(labels)) if k else 0.0
    if k < 2:
        return {**out, "silhouette_native": np.nan, "silhouette_common": np.nan,
                "davies_bouldin": np.nan, "calinski_harabasz": np.nan}
    lab = labels[m]
    if native_metric == "precomputed":
        out["silhouette_native"] = float(silhouette_score(data["gower"][np.ix_(m, m)], lab, metric="precomputed"))
    elif native_metric == "jaccard":
        out["silhouette_native"] = float(silhouette_score(data["jaccard"][np.ix_(m, m)], lab, metric="precomputed"))
    elif native_metric == "hamming":
        out["silhouette_native"] = float(silhouette_score(data["reps"]["binary"][m], lab, metric="hamming"))
    else:
        out["silhouette_native"] = float(silhouette_score(X[m], lab))
    out["silhouette_common"] = float(silhouette_score(X[m], lab))
    out["davies_bouldin"] = float(davies_bouldin_score(X[m], lab))
    out["calinski_harabasz"] = float(calinski_harabasz_score(X[m], lab))
    return out


def information(labels, data):
    """How much of the multi-activity structure a grouping captures (comparable to the baseline)."""
    m, k = _valid(labels)
    if k < 2:
        return {key: np.nan for key in ("explained_mix_variance_r2", "within_group_jaccard_similarity",
                "between_group_jaccard_similarity", "activity_coverage", "activity_separation_cramers_v",
                "activity_separation_epsilon_sq", "mean_nmi_with_each_activity")} | {"per_activity_cramers_v": {}}
    X = data["reps"]["hellinger_share"][m]
    B = data["reps"]["binary"][m].astype(bool)
    lab = labels[m]
    tot = ((X - X.mean(0)) ** 2).sum()
    within = sum(((X[lab == g] - X[lab == g].mean(0)) ** 2).sum() for g in np.unique(lab))
    J = 1 - data["jaccard"][np.ix_(m, m)]
    same = lab[:, None] == lab[None, :]
    np.fill_diagonal(same, False)
    diff = lab[:, None] != lab[None, :]
    # Activity coverage: share of each household's activities that are "typical" (>=40% prevalence)
    # in its own group. Low coverage = the grouping hides much of how households earn.
    cover = []
    for g in np.unique(lab):
        prev = B[lab == g].mean(0) >= 0.40
        Bg = B[lab == g]
        cover.append((Bg & prev).sum(1) / Bg.sum(1))
    cramer, eps = [], []
    for j in range(B.shape[1]):
        tab = pd.crosstab(lab, B[:, j])
        if tab.shape[1] < 2:
            cramer.append(0.0)
        else:
            chi2 = stats.chi2_contingency(tab, correction=False)[0]
            cramer.append(float(np.sqrt(chi2 / (len(lab) * (min(tab.shape) - 1)))))
        groups = [data["share"][m][lab == g, j] for g in np.unique(lab)]
        try:
            H = stats.kruskal(*groups).statistic
            eps.append(float(max(0.0, (H - k + 1) / (len(lab) - k))))
        except ValueError:
            eps.append(0.0)
    secondary_nmi = float(np.mean([normalized_mutual_info_score(lab, B[:, j]) for j in range(B.shape[1])]))
    return {
        "explained_mix_variance_r2": float(1 - within / tot),
        "within_group_jaccard_similarity": float(J[same].mean()),
        "between_group_jaccard_similarity": float(J[diff].mean()),
        "activity_coverage": float(np.concatenate(cover).mean()),
        "activity_separation_cramers_v": float(np.mean(cramer)),
        "activity_separation_epsilon_sq": float(np.mean(eps)),
        "mean_nmi_with_each_activity": secondary_nmi,
        "per_activity_cramers_v": dict(zip(ACTIVITY_IDS, cramer)),
    }


def _ari_overlap(ref, idx, lab_sub):
    """ARI between reference labels and labels found on a resample, on the resampled households.
    Noise in either is kept as its own label so dropping households to noise is penalised."""
    u, first = np.unique(idx, return_index=True)
    return adjusted_rand_score(ref[u], lab_sub[first])


def _sub_data(data, idx):
    d = {"reps": {k: v[idx] for k, v in data["reps"].items()}, "share": data["share"][idx],
         "context": data["context"].iloc[idx].reset_index(drop=True)}
    if "gower" in data:
        d["gower"] = data["gower"][np.ix_(idx, idx)]
    if "jaccard" in data:
        d["jaccard"] = data["jaccard"][np.ix_(idx, idx)]
    return d


def clusterwise_jaccard(ref, idx, lab_sub):
    """Hennig (2007) cluster-wise stability: best Jaccard match of each reference group in a resample."""
    u, first = np.unique(idx, return_index=True)
    r, s = ref[u], lab_sub[first]
    out = {}
    for g in np.unique(ref[ref >= 0]):
        A = set(np.where(r == g)[0])
        if not A:
            continue
        best = 0.0
        for h in np.unique(s[s >= 0]):
            Bset = set(np.where(s == h)[0])
            best = max(best, len(A & Bset) / len(A | Bset))
        out[int(g)] = best
    return out


def stability(method, k, data, ref, n_boot=30, n_seeds=20, sizes=(0.5, 0.7, 0.9), n_sub=8):
    rng = np.random.default_rng(SEED)
    n = len(ref)
    boot, cw = [], {}
    for b in range(n_boot):
        idx = rng.choice(n, n, replace=True)
        lab, _ = fit(method, _sub_data(data, idx), k, seed=SEED + b)
        boot.append(_ari_overlap(ref, idx, lab))
        for g, v in clusterwise_jaccard(ref, idx, lab).items():
            cw.setdefault(g, []).append(v)
    deterministic = method in ("ward", "avg_jaccard", "avg_gower", "dbscan", "hdbscan")
    seeds = [1.0] if deterministic or n_seeds <= 1 else [
        adjusted_rand_score(ref, fit(method, data, k, seed=s)[0]) for s in range(1000, 1000 + n_seeds)]
    by_size = {}
    for frac in (sizes if n_sub else ()):
        vals = []
        for r in range(n_sub):
            idx = np.sort(rng.choice(n, int(frac * n), replace=False))
            lab, _ = fit(method, _sub_data(data, idx), k, seed=SEED + r)
            vals.append(adjusted_rand_score(ref[idx], lab))
        by_size[f"{int(frac * 100)}%"] = float(np.mean(vals))
    return {"bootstrap_ari_mean": float(np.mean(boot)), "bootstrap_ari_p05": float(np.percentile(boot, 5)),
            "seed_ari_mean": float(np.mean(seeds)), "seed_ari_min": float(np.min(seeds)),
            "seed_test": "not applicable (deterministic)" if deterministic else f"{n_seeds} seeds",
            "subsample_ari": by_size,
            "clusterwise_jaccard": {g: float(np.mean(v)) for g, v in cw.items()}}


def diversity_by_group(labels, data, n_activities):
    from .features import diversity
    div = diversity(data["share"])
    out = {}
    for g in np.unique(labels):
        m = labels == g
        out[int(g)] = {"mean_activities": float(n_activities[m].mean()), "mean_entropy": float(div[m].mean())}
    return out

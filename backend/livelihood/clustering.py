"""Unsupervised algorithms, each paired with the representation and distance it suits.

| Algorithm                      | Representation        | Distance            | Why it is here                            |
|--------------------------------|-----------------------|---------------------|-------------------------------------------|
| K-Means                        | Hellinger effort share| Euclidean=Hellinger | Compositional mix, compact groups         |
| Gaussian Mixture               | Hellinger effort share| Mahalanobis (model) | Soft membership, elliptical groups        |
| Agglomerative (Ward)           | Hellinger effort share| Euclidean           | Hierarchy of livelihood mixes             |
| Agglomerative (average)        | Binary activity set   | Jaccard             | Pure "which activities" view, no weights  |
| Agglomerative (average)        | Mixed                 | Gower               | Activities + land, education, size        |
| K-Modes                        | Binary activity set   | Matching            | Categorical-native centroid method        |
| K-Prototypes                   | Binary + numeric      | Matching + Euclid   | Mixed-data centroid method                |
| DBSCAN                         | Hellinger effort share| Euclidean           | Density groups + explicit noise           |
| HDBSCAN                        | Hellinger effort share| Euclidean           | Variable-density groups + noise           |
"""
import warnings

import numpy as np
from sklearn.cluster import DBSCAN, HDBSCAN, AgglomerativeClustering, KMeans
from sklearn.mixture import GaussianMixture
from sklearn.neighbors import NearestNeighbors

from .config import SEED

warnings.filterwarnings("ignore", category=UserWarning)

K_METHODS = ["kmeans", "gmm", "ward", "avg_jaccard", "avg_gower", "kmodes", "kprototypes"]
DENSITY_METHODS = ["dbscan", "hdbscan"]
METHOD_INFO = {
    "kmeans": ("K-Means", "hellinger_share", "euclidean"),
    "gmm": ("Gaussian Mixture", "hellinger_share", "euclidean"),
    "ward": ("Agglomerative (Ward)", "hellinger_share", "euclidean"),
    "avg_jaccard": ("Agglomerative (average, Jaccard)", "binary", "jaccard"),
    "avg_gower": ("Agglomerative (average, Gower)", "gower", "precomputed"),
    "kmodes": ("K-Modes", "binary", "hamming"),
    "kprototypes": ("K-Prototypes", "mixed", "precomputed"),   # scored with Gower (mixed data)
    "dbscan": ("DBSCAN", "hellinger_share", "euclidean"),
    "hdbscan": ("HDBSCAN", "hellinger_share", "euclidean"),
}


def jaccard_matrix(B):
    B = B.astype(bool)
    inter = B.astype(np.float32) @ B.T.astype(np.float32)
    cnt = B.sum(1).astype(np.float32)
    union = cnt[:, None] + cnt[None, :] - inter
    D = 1 - np.where(union > 0, inter / np.maximum(union, 1), 1)
    np.fill_diagonal(D, 0)
    return D


def dbscan_eps(X, min_samples):
    """eps from the k-distance curve: the point of maximum curvature (knee)."""
    d, _ = NearestNeighbors(n_neighbors=min_samples).fit(X).kneighbors(X)
    k = np.sort(d[:, -1])
    x = np.linspace(0, 1, len(k))
    y = (k - k.min()) / (k.max() - k.min() + 1e-12)
    eps = float(k[np.argmax(x - y)])  # farthest point below the chord
    # Bootstrap samples contain exact duplicates (distance 0); keep eps strictly positive.
    return max(eps, float(k[k > 0].min()) if (k > 0).any() else 1e-6)


def fit(method, data, k=None, seed=SEED):
    """Return (labels, model or None). data: dict with reps, binary, gower, context."""
    X = data["reps"]["hellinger_share"]
    if method == "kmeans":
        m = KMeans(n_clusters=k, n_init=20, random_state=seed).fit(X)
        return m.labels_, m
    if method == "gmm":
        m = GaussianMixture(n_components=k, covariance_type="diag", n_init=3, reg_covar=1e-3,
                            random_state=seed).fit(X)
        return m.predict(X), m
    if method == "ward":
        return AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(X), None
    if method == "avg_jaccard":
        return AgglomerativeClustering(n_clusters=k, metric="precomputed", linkage="average"
                                       ).fit_predict(data["jaccard"]), None
    if method == "avg_gower":
        return AgglomerativeClustering(n_clusters=k, metric="precomputed", linkage="average"
                                       ).fit_predict(data["gower"]), None
    if method == "kmodes":
        from kmodes.kmodes import KModes
        m = KModes(n_clusters=k, init="Huang", n_init=5, random_state=seed).fit(data["reps"]["binary"].astype(int))
        return m.labels_, m
    if method == "kprototypes":
        from kmodes.kprototypes import KPrototypes
        ctx = data["context"].copy()
        ctx = ctx.fillna(ctx.median())
        num = ((ctx - ctx.mean()) / (ctx.std() + 1e-9)).to_numpy()
        Xm = np.hstack([num, data["reps"]["binary"].astype(int)])
        cat_idx = list(range(num.shape[1], Xm.shape[1]))
        m = KPrototypes(n_clusters=k, init="Cao", n_init=3, random_state=seed).fit(Xm, categorical=cat_idx)
        return m.labels_, m
    if method == "dbscan":
        ms = 2 * X.shape[1]
        return DBSCAN(eps=dbscan_eps(X, ms), min_samples=ms).fit_predict(X), None
    if method == "hdbscan":
        return HDBSCAN(min_cluster_size=max(25, len(X) // 100), min_samples=10).fit_predict(X), None
    raise ValueError(method)


def assign_nearest(X_fit, labels_fit, X_new):
    """Assign new rows to the nearest centroid of fitted groups (noise -1 ignored)."""
    groups = [g for g in np.unique(labels_fit) if g >= 0]
    cents = np.vstack([X_fit[labels_fit == g].mean(0) for g in groups])
    d = ((X_new[:, None, :] - cents[None]) ** 2).sum(-1)
    return np.array(groups)[np.argmin(d, 1)]

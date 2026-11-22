"""Clustering, evaluation metrics, stability, baseline comparison and leakage."""
from pathlib import Path

import numpy as np
from sklearn.metrics import adjusted_rand_score

from livelihood import features
from livelihood.clustering import fit, jaccard_matrix
from livelihood.evaluation import information, internal, stability
from livelihood.preprocessing import validate


def _data(raw):
    df, _ = validate(raw)
    F = features.build(df)
    return df, {"reps": F["reps"], "share": F["share"], "context": F["context"], "share_basis": F["share_basis"],
                "jaccard": jaccard_matrix(F["reps"]["binary"])}


def test_clustering_recovers_planted_structure(demo_raw):
    """The generator plants regimes; unsupervised K-Means must find them far above chance.
    The generator truth is used ONLY here, never by the pipeline."""
    raw, truth = demo_raw
    df, data = _data(raw)
    lab, _ = fit("kmeans", data, 6)
    t = truth.set_index("household_id").loc[df.household_id, "generator_regime"].to_numpy()
    assert adjusted_rand_score(t, lab) > 0.35
    rand = np.random.default_rng(0).permutation(lab)
    assert adjusted_rand_score(t, rand) < 0.05


def test_pipeline_never_reads_generator_truth():
    src = Path(__file__).resolve().parents[1] / "livelihood"
    offenders = [p.name for p in src.rglob("*.py") if p.name != "synthetic.py" and "generator_truth" in p.read_text(encoding="utf-8")]
    assert offenders == []


def test_metrics_on_perfectly_separated_toy():
    X = np.vstack([np.tile([1, 0, 0], (20, 1)), np.tile([0, 1, 0], (20, 1)), np.tile([0, 0, 1], (20, 1))]).astype(float)
    lab = np.repeat([0, 1, 2], 20)
    data = {"reps": {"hellinger_share": X, "binary": X}, "share": X, "jaccard": jaccard_matrix(X)}
    m = internal(lab, data, "euclidean")
    assert m["silhouette_common"] > 0.99 and m["noise_pct"] == 0
    info = information(lab, data)
    assert info["activity_coverage"] == 1.0
    assert info["explained_mix_variance_r2"] > 0.99


def test_noise_is_excluded_and_reported():
    X = np.vstack([np.tile([1, 0], (10, 1)), np.tile([0, 1], (10, 1))]).astype(float)
    lab = np.array([0] * 9 + [-1] + [1] * 10)
    data = {"reps": {"hellinger_share": X, "binary": X}, "share": X, "jaccard": jaccard_matrix(X)}
    m = internal(lab, data, "euclidean")
    assert abs(m["noise_pct"] - 5.0) < 1e-9


def test_stability_reports_all_tests(demo_raw):
    _, data = _data(demo_raw[0])
    lab, _ = fit("kmeans", data, 5)
    st = stability("kmeans", 5, data, lab, n_boot=4, n_seeds=3, sizes=(0.7,), n_sub=2)
    for k in ("bootstrap_ari_mean", "seed_ari_mean", "subsample_ari", "clusterwise_jaccard"):
        assert k in st
    assert 0 <= st["bootstrap_ari_mean"] <= 1
    assert set(st["clusterwise_jaccard"]) == set(range(5))


def test_deterministic_method_seed_test_marked_not_applicable(demo_raw):
    _, data = _data(demo_raw[0])
    lab, _ = fit("ward", data, 4)
    st = stability("ward", 4, data, lab, n_boot=2, n_seeds=3, sizes=(), n_sub=0)
    assert st["seed_test"].startswith("not applicable")

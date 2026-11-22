"""Ingestion, validation, features and baseline."""
import numpy as np
import pandas as pd
import pytest

from livelihood import baseline, features
from livelihood.clustering import jaccard_matrix
from livelihood.config import ACTIVITY_IDS
from livelihood.data.synthetic import generate
from livelihood.preprocessing import MixedSourceError, validate


def test_generator_is_deterministic_and_labelled():
    a, _ = generate(n=200, seed=3)
    b, _ = generate(n=200, seed=3)
    pd.testing.assert_frame_equal(a, b)
    assert set(a.data_source) == {"SYNTHETIC_DEMO"}
    assert not any("caste" in c.lower() for c in a.columns)


def test_validation_removes_duplicates_and_bad_values(demo_raw):
    raw, _ = demo_raw
    df, rep = validate(raw)
    assert rep["exact_duplicate_rows_removed"] == 30
    assert df.household_id.is_unique
    assert (df.land_owned_acres.dropna() >= 0).all()
    for a in ACTIVITY_IDS:
        assert df[f"months_{a}"].dropna().between(0, 12).all()
    assert df.primary_occupation.dropna().isin(ACTIVITY_IDS).all()
    assert rep["rows_out"] == len(df) == rep["rows_in"] - 30


def test_raw_data_is_not_modified(demo_raw):
    raw, _ = demo_raw
    before = raw.copy()
    validate(raw)
    pd.testing.assert_frame_equal(raw, before)


def test_pii_columns_are_dropped(demo_raw):
    raw, _ = demo_raw
    r = raw.assign(head_name="x", phone_number="9", caste="y")
    df, rep = validate(r)
    assert {"head_name", "phone_number", "caste"} <= set(rep["pii_columns_dropped"])
    assert not {"head_name", "phone_number", "caste"} & set(df.columns)


def test_synthetic_and_real_never_mixed(demo_raw):
    raw, _ = demo_raw
    mixed = raw.copy()
    mixed.loc[:5, "data_source"] = "PLFS"
    with pytest.raises(MixedSourceError):
        validate(mixed)


def test_missing_values_are_not_invented(demo_raw):
    raw, _ = demo_raw
    df, rep = validate(raw)
    assert df.land_owned_acres.isna().sum() > 0           # still missing after cleaning
    F = features.build(df)
    no_income = ~df.income_info_available.astype(bool).to_numpy()
    assert (F["share_basis"][no_income] == "months").all()


def test_effort_shares_are_valid_compositions(demo_raw):
    df, _ = validate(demo_raw[0])
    F = features.build(df)
    S = F["share"]
    assert np.allclose(S.sum(1), 1)
    assert (S >= 0).all()
    B = F["reps"]["binary"]
    assert ((S > 0) == (B > 0)).all()                       # share only where an activity is reported
    assert np.allclose(F["reps"]["hellinger_share"] ** 2, S)


def test_gower_and_jaccard_are_proper_dissimilarities(demo_raw):
    df, _ = validate(demo_raw[0])
    F = features.build(df)
    G = features.gower_matrix(F["reps"]["binary"][:120], F["context"].iloc[:120])
    J = jaccard_matrix(F["reps"]["binary"][:120])
    for D in (G, J):
        assert np.allclose(D, D.T, atol=1e-6)
        assert np.allclose(np.diag(D), 0)
        assert D.min() >= -1e-6 and D.max() <= 1 + 1e-6


def test_baseline_uses_primary_occupation_only(demo_raw):
    df, _ = validate(demo_raw[0])
    codes, names, order = baseline.baseline_labels(df)
    assert set(names) <= set(order)
    assert (codes[names == "Not recorded"] == -1).all()
    dairy = df.primary_occupation == "dairy"
    assert (names[dairy.to_numpy()] == "Livestock").all()

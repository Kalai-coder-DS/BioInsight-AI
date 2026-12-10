"""Tests for the machine-learning pipeline. SYNTHETIC data only (built-in effects), never findings."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.base import clone
from sklearn.model_selection import StratifiedGroupKFold

from bioinsight.analysis import ml
from tests.test_eda import synthetic


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    tg, ts = synthetic(n_genes=300, n_patients=20, effect=1.5, seed=1)
    vg, vs = synthetic(n_genes=300, n_patients=15, effect=1.5, seed=2)
    vg = vg + 3.0                                   # a different 'chip' scale for the external set
    res = ml.train_and_evaluate(tg, ts, vg, vs, k_features=20, n_splits=5, repeats=1, seed=0)
    out = tmp_path_factory.mktemp("ml")
    paths = ml.save_results(res, out / "models", out / "results")
    return res, paths, (tg, ts, vg, vs)


def test_rank_transform_is_per_sample():
    g = pd.DataFrame({"a": [1.0, 5.0, 3.0], "b": [100.0, 0.0, 50.0]}, index=["x", "y", "z"])
    r = ml.rank_transform(g)
    assert r["a"].tolist() == pytest.approx([1 / 3, 1.0, 2 / 3]) and r["b"].tolist() == pytest.approx([1.0, 1 / 3, 2 / 3])


def test_cv_never_puts_a_patient_on_both_sides():
    g, s = synthetic(n_genes=50, n_patients=12)
    x, y, groups = ml.build_xy(g, s, list(g.index))
    for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=0).split(x, y, groups):
        assert not set(groups[tr]) & set(groups[te])


def test_study_standardisation_does_not_change_cv_results():
    """Per-gene affine changes are invisible to every model, so the label-free study step cannot leak."""
    g, s = synthetic(n_genes=120, n_patients=12, effect=0.7, seed=5)
    x, y, groups = ml.build_xy(g, s, list(g.index))
    raw = ml.rank_transform(g.loc[x.columns]).T
    models = ml.make_models(10, 0)
    a, _ = ml.grouped_cv(models, x, y, groups, 4, 1, 0)
    b, _ = ml.grouped_cv(models, raw, y, groups, 4, 1, 0)
    pd.testing.assert_frame_equal(a, b, atol=1e-6)


def test_models_beat_baseline_in_cv_and_externally(trained):
    res, _, _ = trained
    cv = res.cv_summary["roc_auc_mean"]
    assert cv["Baseline (majority class)"] == pytest.approx(0.5)
    assert cv.drop("Baseline (majority class)").min() > 0.9
    assert res.external.drop("Baseline (majority class)")["balanced_accuracy"].min() > 0.9


def test_shuffled_labels_score_near_chance_but_leaky_selection_does_not(trained):
    sc = trained[0].shuffled_check
    assert 0.25 < sc["honest_auc_mean"] < 0.65
    assert sc["leaky_auc_mean"] > 0.8


def test_selection_frequency_finds_built_in_genes(trained):
    top = trained[0].selection_frequency.head(20).index
    assert len(set(top) & {f"G{i}" for i in range(30)}) >= 18


def test_save_and_reload_gives_identical_predictions(trained):
    res, paths, (_, _, vg, _) = trained
    for name, path in paths.items():
        bundle = ml.load_model(path)
        assert bundle["features"] == res.features
        before = ml.scores(res.fitted[name], ml.study_standardise(ml.rank_transform(vg.loc[res.features]).T))
        after = ml.predict_with_bundle(bundle, vg)["score"].to_numpy()
        assert np.allclose(before, after)


def test_load_rejects_foreign_file(tmp_path):
    import joblib
    path = tmp_path / "x.joblib"
    joblib.dump({"something": 1}, path)
    with pytest.raises(ml.MLError, match="not a BioInsight model"):
        ml.load_model(path)


def test_prediction_requires_all_genes_and_enough_samples(trained):
    _, paths, (_, _, vg, _) = trained
    bundle = ml.load_model(next(iter(paths.values())))
    with pytest.raises(ml.MLError, match="missing"):
        ml.predict_with_bundle(bundle, vg.drop(index=bundle["features"][:3]))
    with pytest.raises(ml.MLError, match="at least 10"):
        ml.predict_with_bundle(bundle, vg.iloc[:, :5])


def test_too_few_shared_genes_raises():
    tg, ts = synthetic(n_genes=50, n_patients=8)
    with pytest.raises(ml.MLError, match="shared"):
        ml.train_and_evaluate(tg, ts, tg.iloc[:10], ts, k_features=20)


def test_importances_have_directions_for_linear_models(trained):
    imp = trained[0].importances
    assert set(imp["Logistic regression"]["direction"]) <= {"pushes towards tumour", "pushes towards normal"}
    assert "direction" not in imp["Random forest"]

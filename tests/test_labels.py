"""Tests for Tumour/Normal labelling and patient pairing."""

from __future__ import annotations

import pandas as pd
import pytest

from bioinsight.data.labels import NORMAL, TUMOUR, LabelError, assign_labels, summarise_pairing
from tests.conftest import RULES


def _samples(titles, tissues):
    return pd.DataFrame({"title": titles, "char_tissue": tissues},
                        index=pd.Index([f"GSM{i}" for i in range(len(titles))], name="sample_id"))


def test_normal_checked_before_tumour():
    s = _samples(["Case 7 A", "Case 7 B", "Case 8 A"],
                 ["non-tumor lung", "lung adenocarcinoma", "adjacent normal tissue of cancer patient"])
    out = assign_labels(s, RULES)
    assert out["label"].tolist() == [NORMAL, TUMOUR, NORMAL]
    assert out["patient_id"].tolist() == ["7", "7", "8"]


def test_unlabelled_sample_raises_with_its_id():
    s = _samples(["x 1", "y 2"], ["tumour", "blood"])
    with pytest.raises(LabelError, match="GSM1"):
        assign_labels(s, RULES)


def test_pairing_summary():
    s = _samples(["P1 t", "P1 n", "P2 t", "P3 n", "P4 t", "P4 t"],
                 ["tumor", "normal", "tumor", "normal", "tumor", "tumor"])
    summary = summarise_pairing(assign_labels(s, RULES))
    assert (summary.patients, summary.complete_pairs, summary.tumour_only, summary.normal_only) == (4, 1, 2, 1)
    assert summary.conflicts == ["4"]
    assert summary.fully_paired is False


def test_fully_paired():
    s = _samples(["P1 t", "P1 n"], ["tumor", "normal"])
    assert summarise_pairing(assign_labels(s, RULES)).fully_paired

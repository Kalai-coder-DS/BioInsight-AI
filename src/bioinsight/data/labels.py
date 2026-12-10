"""Assign Tumour / Normal labels and patient IDs from GEO sample descriptions.

Labels are never guessed silently: every sample must match exactly one rule,
otherwise preprocessing stops and lists the samples that need attention.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import pandas as pd

from bioinsight.config import LabelRules

TUMOUR = "Tumour"
NORMAL = "Normal"
TEXT_FIELDS_PREFIXES = ("title", "source_name", "characteristics", "char_", "description")


class LabelError(ValueError):
    """Raised when samples cannot be labelled unambiguously."""


@dataclass
class PairingSummary:
    patients: int
    complete_pairs: int
    tumour_only: int
    normal_only: int
    conflicts: list[str]   # patients with more than one sample of the same label

    @property
    def fully_paired(self) -> bool:
        return self.tumour_only == 0 and self.normal_only == 0 and not self.conflicts


def _sample_text(row: pd.Series) -> str:
    parts = [str(v) for k, v in row.items()
             if isinstance(v, str) and k.startswith(TEXT_FIELDS_PREFIXES)]
    return " | ".join(parts)


def assign_labels(samples: pd.DataFrame, rules: LabelRules) -> pd.DataFrame:
    """Return a copy of samples with 'label', 'label_evidence' and 'patient_id' columns."""
    normal_re = re.compile(rules.normal_pattern, re.IGNORECASE)
    tumour_re = re.compile(rules.tumour_pattern, re.IGNORECASE)
    patient_re = re.compile(rules.patient_id_pattern)

    out = samples.copy()
    labels, evidence, patients, unlabelled = [], [], [], []
    for sample_id, row in out.iterrows():
        text = _sample_text(row)
        normal_hit = normal_re.search(text)
        tumour_hit = tumour_re.search(text)
        if normal_hit:  # normal checked first: 'non-tumor', 'adjacent normal' are normal tissue
            labels.append(NORMAL)
            evidence.append(normal_hit.group(0))
        elif tumour_hit:
            labels.append(TUMOUR)
            evidence.append(tumour_hit.group(0))
        else:
            labels.append(None)
            evidence.append("")
            unlabelled.append(f"{sample_id}: {text[:120]}")
        match = patient_re.search(str(row.get("title", "")))
        patients.append(match.group(1) if match and match.groups() else (match.group(0) if match else None))

    if unlabelled:
        raise LabelError("These samples match neither the tumour nor the normal pattern in config.yaml:\n  "
                         + "\n  ".join(unlabelled))
    out["label"] = labels
    out["label_evidence"] = evidence
    out["patient_id"] = patients
    return out


def summarise_pairing(labelled: pd.DataFrame) -> PairingSummary:
    known = labelled.dropna(subset=["patient_id"])
    counts = known.groupby(["patient_id", "label"]).size().unstack(fill_value=0)
    for col in (TUMOUR, NORMAL):
        if col not in counts:
            counts[col] = 0
    conflicts = sorted(counts.index[(counts[TUMOUR] > 1) | (counts[NORMAL] > 1)].astype(str))
    return PairingSummary(
        patients=int(len(counts)),
        complete_pairs=int(((counts[TUMOUR] == 1) & (counts[NORMAL] == 1)).sum()),
        tumour_only=int(((counts[TUMOUR] >= 1) & (counts[NORMAL] == 0)).sum()),
        normal_only=int(((counts[NORMAL] >= 1) & (counts[TUMOUR] == 0)).sum()),
        conflicts=conflicts,
    )

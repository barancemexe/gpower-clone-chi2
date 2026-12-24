"""Motoru G*Power 3.1.9.7'den elle toplanan vektörlerle karşılaştırır.

exp_* sütunları boş olan satırlar atlanır: beklenen değer yalnızca G*Power'dan yazılır.
"""
import csv
from pathlib import Path

import pytest

from engine import analyze

PATH = Path(__file__).resolve().parent.parent / "oracle" / "chi2_vectors.csv"
ROWS = list(csv.DictReader(PATH.open(encoding="utf-8-sig", newline="")))


def num(text):
    """G*Power Türkçe Windows'ta ondalık virgül gösterir; ikisi de kabul edilir."""
    text = (text or "").strip().replace(",", ".")
    return float(text) if text else None


def test_file_has_30_unique_vectors():
    assert len({r["id"] for r in ROWS}) == len(ROWS) >= 30


@pytest.mark.parametrize("row", ROWS, ids=lambda r: r["id"])
def test_vector(row):
    expected = {k.removeprefix("exp_"): num(v) for k, v in row.items() if k.startswith("exp_")}
    expected = {k: v for k, v in expected.items() if v is not None}
    if not expected:
        pytest.skip("G*Power değeri henüz girilmedi")
    inputs = {k: num(row[k]) for k in ("w", "alpha", "power", "beta_alpha_ratio", "n_total", "df")}
    got = analyze({"test": "chi2-contingency", "mode": row["mode"], **inputs})
    for name, want in expected.items():
        if name == "n_total":
            assert got[name] == want
        else:  # sözleşme 6: mutlak ya da göreli 1e-6
            assert got[name] == pytest.approx(want, rel=1e-6, abs=1e-6)

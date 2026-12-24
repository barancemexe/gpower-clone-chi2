"""600 a-priori/post-hoc ve 300 bonus mod vektörüyle ölçek testi. Beklenen değerler src/engine.py kullanılmadan üretilir.

Motor dağılımları saf Python ile hesaplar; burada scipy ve statsmodels bağımsız kaynaktır.
- N   : statsmodels GofChisquarePower ile güç(N) >= hedef ve güç(N-1) < hedef.
- Güç ve kritik değer: scipy.stats.
- Bonus modlar: tanım denklemi scipy.optimize.brentq ile ayrıca çözülür.

    python tests/test_scale.py      # oracle/scale_vectors.csv dosyasını yazar
"""
import csv
import math
import random
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import brentq
from scipy.stats import chi2, ncx2
from statsmodels.stats.power import GofChisquarePower

COUNT, SEED = 600, 301
STATS = GofChisquarePower()


def sm_power(w, alpha, df, n):
    return float(STATS.power(w, n, alpha, n_bins=df + 1))


def smallest_n(w, alpha, df, power):
    guess = STATS.solve_power(effect_size=w, nobs=None, alpha=alpha, power=power, n_bins=df + 1)
    n = max(2, math.ceil(float(np.squeeze(guess))))
    while sm_power(w, alpha, df, n) < power:
        n += 1
    while n > 2 and sm_power(w, alpha, df, n - 1) >= power:
        n -= 1
    return n


def generate():
    rng = random.Random(SEED)
    for i in range(1, COUNT + 1):
        w = round(rng.uniform(0.05, 0.9), 3)
        alpha = rng.choice([0.001, 0.01, 0.05, 0.1])
        df = rng.choice([1, 1, 2, 3, 4, 6, 9, 12, 20, 50])
        row = {"id": i, "w": w, "alpha": alpha, "df": df}
        if i % 3:
            row |= {"mode": "a-priori", "power": round(rng.uniform(0.5, 0.99), 3)}
            n = row["exp_n_total"] = smallest_n(w, alpha, df, row["power"])
        else:
            n = rng.randint(5, 3000)
            row |= {"mode": "post-hoc", "n_total": n}
        row["exp_critical_chi2"] = float(chi2.isf(alpha, df))
        row["exp_achieved_power"] = float(ncx2.sf(row["exp_critical_chi2"], df, n * w * w))
        yield row


def test_scale():
    from engine import analyze

    rows = list(generate())
    assert len(rows) >= 500
    wrong_n = []
    for r in rows:
        inputs = {k: r.get(k) for k in ("mode", "w", "alpha", "power", "n_total", "df")}
        got = analyze({"test": "chi2-contingency", **inputs})
        if r["mode"] == "a-priori" and got["n_total"] != r["exp_n_total"]:
            wrong_n.append(r["id"])
            continue
        achieved = got["actual_power" if r["mode"] == "a-priori" else "power"]
        assert achieved == pytest.approx(r["exp_achieved_power"], rel=0, abs=1e-10), r
        assert got["critical_chi2"] == pytest.approx(r["exp_critical_chi2"], rel=1e-10)
    assert wrong_n == []


def generate_bonus():
    """(girdi, beklenen) çiftleri; her moddan 100 tane."""
    rng = random.Random(SEED + 1)
    for i in range(300):
        mode = ("compromise", "criterion", "sensitivity")[i % 3]
        df, n = rng.choice([1, 2, 3, 5, 9, 20, 50]), rng.randint(20, 600)
        w, power = round(rng.uniform(0.05, 0.6), 3), round(rng.uniform(0.3, 0.99), 3)
        ncp, top = n * w * w, 20 * (df + n * w * w) + 100
        inputs = {"test": "chi2-contingency", "mode": mode, "n_total": n, "df": df}
        if mode == "criterion":
            c = brentq(lambda x: ncx2.sf(x, df, ncp) - power, 1e-12, top, xtol=1e-13, rtol=1e-14)
            inputs |= {"w": w, "power": power}
            expected = {"ncp": ncp, "critical_chi2": c, "alpha": chi2.sf(c, df)}
        elif mode == "compromise":
            ratio = rng.choice([0.5, 1, 2, 4, 10])
            c = brentq(lambda x: ncx2.cdf(x, df, ncp) - ratio * chi2.sf(x, df), 1e-12, top,
                       xtol=1e-13, rtol=1e-14)
            inputs |= {"w": w, "beta_alpha_ratio": ratio}
            expected = {"ncp": ncp, "critical_chi2": c, "alpha": chi2.sf(c, df),
                        "beta": ncx2.cdf(c, df, ncp), "power": ncx2.sf(c, df, ncp)}
        else:
            alpha = rng.choice([0.001, 0.01, 0.05, 0.1])
            c = chi2.isf(alpha, df)
            ncp = brentq(lambda x: ncx2.sf(c, df, x) - power, 1e-9, 1e4, xtol=1e-13, rtol=1e-14)
            inputs |= {"alpha": alpha, "power": power}
            expected = {"ncp": ncp, "critical_chi2": c, "w": math.sqrt(ncp / n)}
        yield inputs, expected


def test_bonus_modes():
    from engine import analyze

    for inputs, expected in generate_bonus():
        got = analyze(inputs)
        assert set(got) == set(expected)
        for name, want in expected.items():  # sözleşmenin 1e-6 toleransından 100 kat sıkı
            assert got[name] == pytest.approx(float(want), rel=1e-8, abs=1e-8), (inputs, name)


@pytest.mark.parametrize("df,alpha,ncp", [
    (1, 1e-6, 30), (1, 0.9999, 0.01), (200, 0.05, 50), (1000, 0.01, 1e4), (1, 0.05, 1e-6), (50, 0.5, 5e3),
])
def test_extreme_distribution_values(df, alpha, ncp):
    from engine import chi2_critical, noncentral_chi2_tails

    critical = chi2_critical(alpha, df)
    assert critical == pytest.approx(float(chi2.isf(alpha, df)), rel=1e-9)
    lower, upper = noncentral_chi2_tails(critical, df, ncp)
    assert upper == pytest.approx(float(ncx2.sf(critical, df, ncp)), abs=1e-9)
    assert lower + upper == pytest.approx(1, abs=1e-12)


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "oracle" / "scale_vectors.csv"
    fields = ["id", "mode", "w", "alpha", "power", "n_total", "df",
              "exp_n_total", "exp_achieved_power", "exp_critical_chi2"]
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        writer.writerows(generate())
    print(f"Yazildi: {out}")

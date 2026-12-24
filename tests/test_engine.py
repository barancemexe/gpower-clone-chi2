import json

import pytest

import engine
from engine import EngineError, analyze, respond

BASE = {"test": "chi2-contingency", "mode": "a-priori", "w": 0.3, "alpha": 0.05, "power": 0.8, "df": 1}
POST = {"test": "chi2-contingency", "mode": "post-hoc", "w": 0.3, "alpha": 0.05, "n_total": 100, "df": 1}


COMPROMISE = {"test": "chi2-contingency", "mode": "compromise", "w": 0.3, "beta_alpha_ratio": 1,
              "n_total": 100, "df": 5}
CRITERION = {"test": "chi2-contingency", "mode": "criterion", "w": 0.3, "power": 0.95,
             "n_total": 100, "df": 5}
SENSITIVITY = {"test": "chi2-contingency", "mode": "sensitivity", "alpha": 0.05, "power": 0.95,
               "n_total": 100, "df": 5}


@pytest.mark.parametrize("base,change,code,field", [
    (COMPROMISE, {"beta_alpha_ratio": 0}, "OUT_OF_RANGE", "beta_alpha_ratio"),
    (COMPROMISE, {"beta_alpha_ratio": None}, "MISSING_PARAM", "beta_alpha_ratio"),
    (COMPROMISE, {"alpha": 0.05}, "UNKNOWN_PARAM", "alpha"),
    (COMPROMISE, {"n_total": 10**9}, "NO_SOLUTION", "n_total"),
    (CRITERION, {"alpha": 0.05}, "UNKNOWN_PARAM", "alpha"),
    (SENSITIVITY, {"w": 0.3}, "UNKNOWN_PARAM", "w"),
    (SENSITIVITY, {"power": 0.05}, "INCONSISTENT", "power"),
    (BASE, {"mode": "bilinmeyen"}, "UNSUPPORTED", "mode"),
    (BASE, {"w": None}, "MISSING_PARAM", "w"),
    (BASE, {"beta_alpha_ratio": 1}, "UNKNOWN_PARAM", "beta_alpha_ratio"),
    (POST, {"power": 0.8}, "UNKNOWN_PARAM", "power"),
    (BASE, {"w": "nan"}, "INVALID_VALUE", "w"),
    (BASE, {"w": "1_0"}, "INVALID_VALUE", "w"),
    (BASE, {"w": True}, "INVALID_VALUE", "w"),
    (BASE, {"w": float("inf")}, "INVALID_VALUE", "w"),
    (BASE, {"w": "1e999"}, "INVALID_VALUE", "w"),
    (POST, {"n_total": "10.5"}, "INVALID_VALUE", "n_total"),
    (BASE, {"w": -0.1}, "OUT_OF_RANGE", "w"),
    (BASE, {"alpha": 0}, "OUT_OF_RANGE", "alpha"),
    (BASE, {"alpha": 1}, "OUT_OF_RANGE", "alpha"),
    (BASE, {"power": 1}, "OUT_OF_RANGE", "power"),
    (BASE, {"df": 0}, "OUT_OF_RANGE", "df"),
    (POST, {"n_total": 1}, "OUT_OF_RANGE", "n_total"),
    (BASE, {"power": 0.05}, "INCONSISTENT", "power"),
    (BASE, {"power": 0.01}, "INCONSISTENT", "power"),
])
def test_errors(base, change, code, field):
    with pytest.raises(EngineError) as info:
        analyze({**base, **change})
    assert (info.value.code, info.value.field) == (code, field)


def test_text_and_number_inputs_agree():
    assert respond(BASE) == respond({k: str(v) for k, v in BASE.items()})


def test_unexpected_failure_is_json_with_exit_1(monkeypatch):
    monkeypatch.setattr(engine, "chi2_critical", lambda *_: 1 / 0)
    line, code = respond(BASE)
    assert code == 1 and json.loads(line)["error"]

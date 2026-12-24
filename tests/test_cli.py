import json
import time

import pytest

from conftest import run_cli

GOOD = "--test chi2-contingency --mode a-priori --w 0.01 --alpha 0.05 --power 0.8 --df 1".split()


def test_version():
    line, code = run_cli("--version")
    assert code == 0
    assert set(json.loads(line)) == {"contract_version", "name", "engine"}
    assert json.loads(line)["contract_version"] == "1.0.0"


@pytest.mark.parametrize("argv,code,field", [
    ([], "MISSING_PARAM", "test"),
    (["--test", "t2-indep"], "UNSUPPORTED", "test"),
    ([*GOOD[:3], "bilinmeyen"], "UNSUPPORTED", "mode"),
    ([*GOOD, "--w", "0.2"], "INVALID_VALUE", "w"),
    ([*GOOD[:-1]], "INVALID_VALUE", "df"),
    (["fazla", *GOOD], "UNKNOWN_PARAM", None),
])
def test_command_line_errors(argv, code, field):
    line, exit_code = run_cli(*argv)
    assert (json.loads(line)["code"], json.loads(line)["field"], exit_code) == (code, field, 2)


def test_answers_within_two_seconds():
    """Sözleşme 2.1. Makine yükünden etkilenmemek için üç denemenin en iyisi alınır."""
    times = []
    for _ in range(3):
        start = time.perf_counter()
        run_cli(*GOOD)
        times.append(time.perf_counter() - start)
    assert min(times) < 2

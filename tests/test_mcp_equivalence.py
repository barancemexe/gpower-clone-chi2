"""CLI ve MCP aynı istek için karakteri karakterine aynı JSON satırını vermeli.

25 açık vektör sözleşmenin 7. bölümünde zorunludur; gerisi hata yollarını sınar.
"""
import asyncio
import json
from pathlib import Path

import pytest

import agent
from conftest import run_cli_many

VECTORS = Path(__file__).resolve().parent.parent / "oracle" / "public_vectors.jsonl"
PUBLIC = [json.loads(line) for line in VECTORS.read_text(encoding="utf-8").splitlines()]
BASE = {"test": "chi2-contingency", "mode": "a-priori", "w": 0.3, "alpha": 0.05, "power": 0.8, "df": 1}
ERRORS = [
    ({**BASE, "tails": 2}, "UNKNOWN_PARAM", "tails"),
    ({**BASE, "mode": "bilinmeyen"}, "UNSUPPORTED", "mode"),
    ({**BASE, "n_total": 100}, "UNKNOWN_PARAM", "n_total"),
    ({**BASE, "w": "abc"}, "INVALID_VALUE", "w"),
    ({**BASE, "w": "0,3"}, "INVALID_VALUE", "w"),
    ({**BASE, "df": 1.5}, "INVALID_VALUE", "df"),
    ({**BASE, "w": 0}, "OUT_OF_RANGE", "w"),
    ({**BASE, "power": 0.05}, "INCONSISTENT", "power"),
    ({**BASE, "w": 1e-7}, "NO_SOLUTION", "w"),
    ({k: v for k, v in BASE.items() if k != "df"}, "MISSING_PARAM", "df"),
    ({k: v for k, v in BASE.items() if k != "test"}, "MISSING_PARAM", "test"),
]


@pytest.fixture(scope="module")
def answers():
    requests = [v["input"] for v in PUBLIC] + [r for r, _, _ in ERRORS]

    async def through_mcp():
        async with agent.open_mcp_session() as session:
            return [(await agent.call_tool(session, agent.TOOL_NAME, r))[1] for r in requests]

    return list(zip(run_cli_many(requests), asyncio.run(through_mcp()), strict=True))


def test_same_line_everywhere(answers):
    assert len(PUBLIC) == 25
    for (cli_line, _), mcp_line in answers:
        assert cli_line == mcp_line


def test_public_vectors(answers):
    supported = 0
    for vector, ((line, code), _) in zip(PUBLIC, answers):
        got = json.loads(line)
        request = vector["input"]
        if request["test"] != "chi2-contingency":
            assert (got["code"], code) == ("UNSUPPORTED", 2)
            continue
        supported += 1
        assert code == 0 and set(got) == set(vector["expected"])
        for name, want in vector["expected"].items():
            if name == "n_total":
                assert got[name] == want and isinstance(got[name], int)
            else:
                assert got[name] == pytest.approx(want, rel=1e-6, abs=1e-6)
    assert supported == 5


def test_error_codes(answers):
    for (_, code, field), ((line, exit_code), _) in zip(ERRORS, answers[len(PUBLIC):]):
        body = json.loads(line)
        assert (body["code"], body["field"], exit_code) == (code, field, 2) and body["error"]

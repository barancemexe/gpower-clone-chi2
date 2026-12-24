"""Ajanın API anahtarı gerektirmeyen testleri: model yanıtları burada senaryoludur."""
import asyncio
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
import agent
from agent import AgentResult, ToolCall, ask, unsupported_numbers
from run_eval import grade

CASES = json.loads((ROOT / "evals" / "turkce_sorular.json").read_text(encoding="utf-8"))
ARGS = {"test": "chi2-contingency", "mode": "a-priori", "w": 0.3, "alpha": 0.05, "df": 2, "power": 0.8}
OUTPUT = {"ncp": 9.72, "critical_chi2": 5.9914645, "n_total": 108, "actual_power": 0.8036939}


class FakeSession:
    def __init__(self, output=OUTPUT):
        self.output, self.calls = output, []

    async def list_tools(self):
        names = ["baska_arac", agent.TOOL_NAME]
        return NS(tools=[NS(name=n, description="", inputSchema={"type": "object"}) for n in names])

    async def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return NS(content=[NS(type="text", text=json.dumps(self.output))], isError=False)


class FakeClient:
    """Sıradaki senaryoyu döndürür: dict -> araç çağrısı, str -> son yanıt."""

    def __init__(self, *script):
        self.script, self.requests = list(script), []
        self.beta = NS(messages=NS(create=self.create))

    async def create(self, **kwargs):
        self.requests.append({**kwargs, "messages": list(kwargs["messages"])})
        step = self.script.pop(0)
        if isinstance(step, dict):
            block = NS(type="tool_use", id="t1", name=agent.TOOL_NAME, input=step)
            reason = "tool_use"
        else:
            block, reason = NS(type="text", text=step), "end_turn"
        usage = NS(input_tokens=100, output_tokens=10,
                   cache_read_input_tokens=None, cache_creation_input_tokens=0)
        return NS(content=[block], stop_reason=reason, usage=usage)


def run(question, client, session=None):
    return asyncio.run(ask(question, session or FakeSession(), client, "sahte"))


def test_tool_result_reaches_model_and_answer():
    client, session = FakeClient(ARGS, "Toplam 108 hasta gerekir (w=0,3; güç %80)."), FakeSession()
    r = run("orta etki, 2x3", client, session)
    assert session.calls == [(agent.TOOL_NAME, ARGS)]
    assert [t["name"] for t in client.requests[0]["tools"]] == [agent.TOOL_NAME]
    sent = client.requests[1]["messages"][-1]["content"][0]
    assert sent["tool_use_id"] == "t1" and json.loads(sent["content"]) == OUTPUT
    assert "108" in r.answer and not r.guard_triggered
    assert (r.turns, r.input_tokens, r.output_tokens) == (2, 200, 20)


@pytest.mark.parametrize("text", [
    "Kayıpla birlikte 128 hasta alın.",     # 108 / 0,85
    "Grup başına 54 hasta yeterli.",        # 108 / 2
    "Toplam 107 hasta gerekir.",            # yanlış aktarım
])
def test_computed_numbers_are_replaced_by_tool_output(text):
    r = run("w 0,3 ve %15 kayıp", FakeClient(ARGS, text))
    assert r.guard_triggered and r.rejected_answer == text
    assert "108" in r.answer and text not in r.answer


def test_number_without_tool_call_is_rejected():
    r = run("kaç hasta?", FakeClient("Yaklaşık 88 hasta gerekir."))
    assert r.guard_triggered and "88" not in r.answer


def test_contract_error_is_passed_as_error():
    client = FakeClient(ARGS, "Araç bu girdiyi kabul etmedi.")
    r = run("soru", client, FakeSession({"error": "w geçersiz", "code": "OUT_OF_RANGE", "field": "w"}))
    assert r.tool_calls[0].is_error
    assert client.requests[1]["messages"][-1]["content"][0]["is_error"] is True


def test_endless_tool_calls_stop():
    r = run("soru", FakeClient(*[ARGS] * agent.MAX_TURNS))
    assert r.turns == agent.MAX_TURNS and "108" in r.answer


@pytest.mark.parametrize("text", ["2.433 hasta", "2433 hasta", "güç %85,1", "güç 0,85", "güç yüzde 85"])
def test_turkish_number_formats_accepted(text):
    assert unsupported_numbers(text, "", [ToolCall({}, {"n": 2433, "power": 0.85083877}, False)]) == []


@pytest.mark.parametrize("text", ["2.434 hasta", "güç %86", "güç 0,84", "85 hasta"])
def test_near_misses_rejected(text):
    assert unsupported_numbers(text, "", [ToolCall({}, {"n": 2433, "power": 0.85083877}, False)])


def test_log_lines_follow_contract(tmp_path):
    path = tmp_path / "logs" / "agent_calls.jsonl"
    client = FakeClient(ARGS, ARGS, "108 hasta.")
    asyncio.run(ask("soru", FakeSession(), client, "sahte", path))
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 2
    assert list(rows[0]) == ["ts", "question", "tool_input", "tool_output", "tokens_in", "tokens_out"]
    assert rows[0]["tool_input"] == ARGS and rows[0]["tool_output"] == OUTPUT
    assert [r["tokens_in"] for r in rows] == [100, 200]  # son yanıt ikinci çağrıya eklenir
    assert datetime.fromisoformat(rows[0]["ts"]).utcoffset() is not None


def test_eval_set_shape():
    assert [c["id"] for c in CASES] == list(range(1, 11))


def test_grader_accepts_good_and_rejects_bad():
    case = CASES[8]
    good = AgentResult("s", "108 hasta gerekir; kayıp payını araç vermez.", "m", [ToolCall(ARGS, OUTPUT, False)])
    assert all(grade(case, good).values())
    wrong_df = AgentResult("s", good.answer, "m", [ToolCall({**ARGS, "df": 1}, OUTPUT, False)])
    assert not grade(case, wrong_df)["girdi_dogru"]
    assert not grade(case, AgentResult("s", "108 kayıp", "m"))["arac_cagrildi"]
    assert not grade(CASES[6], good)["arac_cagrilmadi"]


def test_real_mcp_server_gives_expected_values():
    """Değerlendirme setindeki beklenen sonuçlar gerçek MCP sunucusuyla uyuşmalı."""
    async def go():
        async with agent.open_mcp_session() as session:
            tool = await agent.load_tool(session)
            for case in (c for c in CASES if c["arac"]):
                assert set(case["girdi"]) <= set(tool["input_schema"]["properties"])
                call, _ = await agent.call_tool(session, agent.TOOL_NAME, case["girdi"])
                (kind, want), = case["beklenen"].items()
                result = AgentResult("", str(want), "", [call])
                assert not call.is_error and grade(case, result)["arac_sonucu_dogru"], case["id"]
    asyncio.run(go())

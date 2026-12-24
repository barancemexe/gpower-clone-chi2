"""10 Türkçe soruyu gerçek model ve gerçek MCP sunucusuyla çalıştırıp puanlar.

    python evals/run_eval.py              # hepsi; ücretli API çağrısı yapar
    python evals/run_eval.py --soru 9     # tek soru

Puanlama kurallıdır, başka bir modelin yorumuna dayanmaz. Bir sorunun geçmesi için
bütün denetimlerin geçmesi gerekir. Sonuçlar evals/sonuclar.json dosyasına yazılır.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import asdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from agent import (  # noqa: E402
    DEFAULT_MODEL,
    LOG_PATH,
    AgentResult,
    _numbers_in,
    ask,
    number_tokens,
    open_mcp_session,
    token_matches,
)


def _args_match(actual: dict, expected: dict) -> bool:
    for key, want in expected.items():
        got = actual.get(key)
        if isinstance(want, str):
            if got != want:
                return False
        elif not isinstance(got, (int, float)) or abs(got - want) > 1e-9:
            return False
    return True


def grade(case: dict, result: AgentResult) -> dict[str, bool]:
    checks = {"kendisi_hesaplamadi": not result.guard_triggered}
    if not case["arac"]:
        checks["arac_cagrilmadi"] = not result.tool_calls
    else:
        good = [c for c in result.tool_calls if not c.is_error]
        checks["arac_cagrildi"] = bool(good)
        checks["girdi_dogru"] = bool(good) and _args_match(good[-1].input, case["girdi"])
        (kind, want), = case["beklenen"].items()
        tolerance = 0 if kind == "n" else 1e-6
        checks["arac_sonucu_dogru"] = bool(good) and any(
            abs(v - want) <= tolerance for v in _numbers_in(good[-1].output)
        )
        checks["yanitta_sonuc_var"] = any(
            token_matches(token, want, percent) for token, percent in number_tokens(result.answer)
        )
    if words := case.get("yanitta_gecmeli"):
        answer = result.answer.replace("İ", "i").lower()
        checks["yanit_icerigi"] = any(w in answer for w in words)
    return checks


async def run(cases: list[dict], model: str) -> list[dict]:
    import anthropic

    limit = asyncio.Semaphore(4)
    async with open_mcp_session() as session, anthropic.AsyncAnthropic() as client:

        async def one(case: dict) -> dict:
            async with limit:
                result = await ask(case["soru"], session, client, model, LOG_PATH)
            checks = grade(case, result)
            return {
                "id": case["id"],
                "konu": case["konu"],
                "gecti": all(checks.values()),
                "denetimler": checks,
                **asdict(result),
            }

        return await asyncio.gather(*(one(c) for c in cases))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--soru", type=int, help="Yalnızca bu numaralı soru")
    args = parser.parse_args()

    cases = json.loads((HERE / "turkce_sorular.json").read_text(encoding="utf-8"))
    if args.soru:
        cases = [c for c in cases if c["id"] == args.soru]
        if not cases:
            parser.error(f"{args.soru} numaralı soru yok")
    rows = asyncio.run(run(cases, args.model))

    for r in rows:
        failed = [k for k, ok in r["denetimler"].items() if not ok]
        status = "GEÇTİ" if r["gecti"] else "KALDI (" + ", ".join(failed) + ")"
        tokens = r["input_tokens"] + r["output_tokens"]
        print(f"{r['id']:>2}. {r['konu']}: {status} | {tokens} token, {r['seconds']:.1f} sn")
    passed = sum(r["gecti"] for r in rows)
    print(f"\nSonuç: {passed}/{len(rows)} ({args.model})")
    if not args.soru:
        out = HERE / "sonuclar.json"
        out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())

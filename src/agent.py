"""Hekimin Türkçe sorusunu power_analysis MCP aracına çeviren ajan.

Ajan istatistik hesabı yapmaz. Bu kural iki yerde uygulanır:
  1. Sistem komutu modele hesap yapmamasını söyler.
  2. unsupported_numbers() son yanıttaki rakamları denetler; soruda, araç
     girdisinde veya araç çıktısında karşılığı olmayan bir sayı varsa yanıt
     atılır ve yerine aracın ham çıktısı gösterilir.

Çalıştırma:  python src/agent.py "2x2 tabloda orta etki, alfa 0,05, güç %80; kaç hasta?"
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOOL_NAME = "power_analysis"
DEFAULT_MODEL = os.environ.get("AGENT_MODEL", "claude-opus-5-6")
MAX_TURNS = 6
LOG_PATH = ROOT / "logs" / "agent_calls.jsonl"

SYSTEM_PROMPT = f"""\
Hekimlere örneklem büyüklüğü ve güç analizinde yardım eden bir asistansın. Yalnızca
ki-kare bağımsızlık (kontenjans tablosu) testini desteklersin ve tek hesap kaynağın
{TOOL_NAME} aracıdır.

Hesap kuralı: Hiçbir istatistiksel sonucu kendin hesaplama, tahmin etme veya hatırladığın
bir tablodan verme. Yanıttaki her sonuç araç çıktısından gelmeli. Araç sonucunu bölme,
çarpma veya düzeltme de hesaptır: grup başına hasta sayısı, kayıp payı eklenmiş örneklem
ya da orandan etki büyüklüğü istenirse aracın bunu vermediğini söyle, sayı yazma.

Soruyu araç girdisine çevirirken yapabileceklerin:
- test: her zaman chi2-contingency.
- mode: "kaç hasta gerekir" -> a-priori; "eldeki N ile güç ne" -> post-hoc;
  "bu N ile saptanabilecek en küçük etki ne" -> sensitivity; "bu N ve güç için alfa ne
  olmalı" -> criterion; "beta/alfa oranına göre alfa ve güç ne olmalı" -> compromise.
- df: r satırlı, c sütunlu tabloda (r-1)(c-1). Grup ve sonuç kategorisi sayısından bul.
- w: hekim sayı verdiyse onu, sözle verdiyse Cohen karşılığını kullan
  (küçük 0.1, orta 0.3, büyük 0.5). Bu bir varsayımdır: hangi değeri varsaydığını yanıtta
  açıkça söyle ve literatürden bir w değeri varsa onun kullanılmasını öner.
- Yüzdeyi ondalığa çevir (%80 -> 0.80). Beta verildiyse güç = 1 - beta.

Eksik bilgi: Aracın seçtiğin mod için zorunlu saydığı alanlardan biri soruda yoksa ya da
sorudan çıkarılamıyorsa aracı çağırma, varsayılan değer de kullanma; eksik olanı kısa bir soruyla iste. Hekim etki
büyüklüğü yerine grup oranlarını verdiyse w değerini iste.

Kapsam dışı: Ortalama karşılaştırması, t testi, ANOVA, korelasyon, sağkalım gibi testlerde
aracı çağırma; yalnızca ki-kare kontenjans testini desteklediğini söyle.

Araç hata döndürürse hatayı sade bir dille aktar, sonuç uydurma.

Yanıt biçimi: Türkçe, en fazla dört cümle. Önce sonucu ver, sonra kullandığın girdileri
(w, alfa, df, güç veya N) yaz ki hekim yanlış anlaşılan bir şeyi fark edebilsin.
"""


@dataclass
class ToolCall:
    input: dict[str, Any]
    output: Any
    is_error: bool
    tokens_in: int = 0
    tokens_out: int = 0


@dataclass
class AgentResult:
    question: str
    answer: str
    model: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    guard_triggered: bool = False
    rejected_numbers: list[str] = field(default_factory=list)
    rejected_answer: str | None = None
    turns: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0


# --- Sayı denetimi ---------------------------------------------------------

_NUMBER = re.compile(r"[0-9]+(?:[.,][0-9]+)*")
_COHEN = (0.1, 0.3, 0.5)


def _readings(token: str) -> list[tuple[float, int]]:
    """Bir sayının olası okunuşları: (değer, ondalık basamak). 2.433 -> 2433 veya 2,433."""
    parts = re.split(r"[.,]", token)
    if len(parts) == 1:
        return [(float(token), 0)]
    readings = [(float("".join(parts[:-1]) + "." + parts[-1]), len(parts[-1]))]
    if parts[0] != "0" and len(parts[0]) <= 3 and all(len(p) == 3 for p in parts[1:]):
        readings.append((float("".join(parts)), 0))
    return readings


def _numbers_in(value: Any) -> list[float]:
    """JSON benzeri bir değerdeki bütün sayılar."""
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, (int, float)):
        return [float(value)]
    if isinstance(value, dict):
        return [n for v in value.values() for n in _numbers_in(v)]
    if isinstance(value, (list, tuple)):
        return [n for v in value for n in _numbers_in(v)]
    return [v for t in _NUMBER.findall(str(value)) for v, _ in _readings(t)]


def token_matches(token: str, value: float, percent: bool = False) -> bool:
    """token, value'nun kendisi ya da yuvarlanmış yazımı mı? Tam sayılar birebir eşleşmeli."""
    for shown, decimals in _readings(token):
        tolerance = 0.5 * 10**-decimals + 1e-9
        if abs(shown - value) <= (tolerance if decimals else 1e-9):
            return True
        if percent and 0 <= value <= 1 and abs(shown - value * 100) <= tolerance:
            return True
    return False


def number_tokens(text: str) -> list[tuple[str, bool]]:
    """Metindeki sayılar ve yüzde olarak yazılıp yazılmadıkları."""
    found = []
    for m in _NUMBER.finditer(text):
        before, after = text[: m.start()].rstrip().lower(), text[m.end() :].lstrip()
        percent = before.endswith(("%", "yüzde")) or after.startswith("%")
        found.append((m.group(), percent))
    return found


def unsupported_numbers(answer: str, question: str, calls: list[ToolCall]) -> list[str]:
    """Yanıtta olup soruda, araç girdisinde veya çıktısında karşılığı olmayan sayılar.

    0-10 arası tam sayılar (tablo boyutu, df) ve Cohen eşikleri serbesttir. Yazıyla
    yazılmış sayılar ("yüz sekiz") bu denetimin dışındadır.
    """
    allowed = [*map(float, range(11)), *_COHEN, *_numbers_in(question)]
    for call in calls:
        allowed += _numbers_in(call.input) + _numbers_in(call.output)
    return [
        token
        for token, percent in number_tokens(answer)
        if not any(token_matches(token, v, percent) for v in allowed)
    ]


def fallback_answer(calls: list[ToolCall]) -> str:
    """Model yanıtı reddedildiğinde, modelden bağımsız olarak üretilen yanıt."""
    ok = [c for c in calls if not c.is_error]
    if not ok:
        return (
            "Bu soruyu hesap aracıyla yanıtlayamadım. Lütfen tablo boyutunu, etki "
            "büyüklüğünü (w), alfayı ve istenen gücü ya da örneklem sayısını belirtin."
        )
    call = ok[-1]
    given = {k: v for k, v in call.input.items() if v is not None}
    output = call.output if isinstance(call.output, dict) else {"sonuç": call.output}
    lines = ["Hesap aracının sonucu (ham çıktı):"]
    lines += [f"- {k}: {v}" for k, v in output.items() if v is not None]
    lines.append("Kullanılan girdiler: " + ", ".join(f"{k}={v}" for k, v in given.items()))
    return "\n".join(lines)


# --- MCP -------------------------------------------------------------------


@asynccontextmanager
async def open_mcp_session(server: Path | None = None):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    server = server or Path(os.environ.get("MCP_SERVER_PATH", ROOT / "src" / "mcp_server.py"))
    if not server.is_file():
        raise FileNotFoundError(f"MCP sunucusu bulunamadı: {server}")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    params = StdioServerParameters(
        command=sys.executable, args=[str(server)], env=env, cwd=str(ROOT)
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


async def load_tool(session) -> dict[str, Any]:
    """Aracın şemasını sunucudan okur; ajan yalnızca bu aracı görür."""
    for tool in (await session.list_tools()).tools:
        if tool.name == TOOL_NAME:
            return {
                "name": tool.name,
                "description": tool.description or "",
                "input_schema": tool.inputSchema,
            }
    raise RuntimeError(f"MCP sunucusu {TOOL_NAME} aracını sunmuyor.")


async def call_tool(session, name: str, arguments: dict[str, Any]) -> tuple[ToolCall, str]:
    if name != TOOL_NAME:
        text = f"Bilinmeyen araç: {name}"
        return ToolCall(arguments, text, True), text
    result = await session.call_tool(name, arguments)
    text = "\n".join(c.text for c in result.content if c.type == "text")
    try:
        output = json.loads(text)
    except json.JSONDecodeError:
        output = text
    # Sözleşme hatası ({"error","code","field"}) normal içerik olarak da gelebilir.
    failed = bool(result.isError) or (isinstance(output, dict) and bool(output.get("error")))
    return ToolCall(arguments, output, failed), text


# --- Ajan döngüsü ----------------------------------------------------------


def write_log(result: AgentResult, path: Path) -> None:
    """Her araç çağrısını sözleşmenin 8. bölümündeki biçimde bir satır olarak ekler.

    Bir çağrının tokenları, çağrıyı isteyen model yanıtınınkidir; son yanıtın tokenları
    son çağrıya eklenir. Böylece bir sorunun satırları toplam harcamayı verir.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as f:
        for call in result.tool_calls:
            row = {
                "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
                "question": result.question,
                "tool_input": call.input,
                "tool_output": call.output,
                "tokens_in": call.tokens_in,
                "tokens_out": call.tokens_out,
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


async def ask(
    question: str, session, client, model: str = DEFAULT_MODEL, log_path: Path | None = None
) -> AgentResult:
    started = time.perf_counter()
    result = AgentResult(question=question, answer="", model=model)
    tool = await load_tool(session)
    messages: list[dict[str, Any]] = [{"role": "user", "content": question}]

    for _ in range(MAX_TURNS):
        response = await client.beta.messages.create(
            model=model,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            tools=[tool],
            messages=messages,
            output_config={"effort": "medium"},
            # Güvenlik sınıflandırıcısı reddederse API isteği yedek modelde yineler.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        result.turns += 1
        usage = response.usage
        tokens_in = (
            usage.input_tokens
            + (usage.cache_read_input_tokens or 0)
            + (usage.cache_creation_input_tokens or 0)
        )
        result.input_tokens += tokens_in
        result.output_tokens += usage.output_tokens
        turn_calls: list[ToolCall] = []

        if response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})
            tool_results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                call, text = await call_tool(session, block.name, block.input)
                turn_calls.append(call)
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": text,
                        "is_error": call.is_error,
                    }
                )
            messages.append({"role": "user", "content": tool_results})
            result.tool_calls += turn_calls
        # Araç çağrısı yoksa bu son yanıttır; tokenları son çağrıya yazılır.
        if charged := turn_calls or result.tool_calls:
            charged[-1].tokens_in += tokens_in
            charged[-1].tokens_out += usage.output_tokens
        if response.stop_reason == "tool_use":
            continue

        if response.stop_reason == "end_turn":
            result.answer = "\n".join(b.text for b in response.content if b.type == "text").strip()
        break  # end_turn, refusal, max_tokens

    if result.answer:
        result.rejected_numbers = unsupported_numbers(result.answer, question, result.tool_calls)
        if result.rejected_numbers:
            result.guard_triggered = True
            result.rejected_answer = result.answer
    if not result.answer or result.guard_triggered:
        result.answer = fallback_answer(result.tool_calls)

    result.seconds = round(time.perf_counter() - started, 3)
    if log_path:
        write_log(result, log_path)
    return result


async def _main(args: argparse.Namespace) -> int:
    import anthropic

    try:
        async with open_mcp_session() as session, anthropic.AsyncAnthropic() as client:
            result = await ask(args.soru, session, client, args.model, LOG_PATH)
    except Exception as exc:
        while isinstance(exc, ExceptionGroup):  # MCP istemcisi hataları gruba sarar
            exc = exc.exceptions[0]
        if isinstance(exc, anthropic.AuthenticationError):
            message = "Claude API kimliği geçersiz. ANTHROPIC_API_KEY değerini denetleyin."
        elif isinstance(exc, anthropic.APIError):
            message = f"Claude API hatası: {exc}"
        elif isinstance(exc, (anthropic.AnthropicError, FileNotFoundError, RuntimeError, TypeError)):
            message = f"Hata: {exc}"
        else:
            raise
        print(message, file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    else:
        print(result.answer)
    return 0


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows konsolu
    parser = argparse.ArgumentParser(description="Ki-kare güç analizi ajanı")
    parser.add_argument("soru", help="Hekimin Türkçe sorusu")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--json", action="store_true", help="Araç çağrıları, token ve süreyi de yaz")
    return asyncio.run(_main(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())

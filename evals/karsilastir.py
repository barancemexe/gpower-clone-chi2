"""MCP ajanı ile G*Power GUI (ekran görüntüsü) yolunu karşılaştırır.

    python evals/karsilastir.py      # reports/TOKEN_SURE.md dosyasını yazar

MCP kolu : evals/sonuclar.json (run_eval.py üretir).
GUI kolu : olcum/gui/<soru no>/01.png, 02.png ... her adımın ekran görüntüsü ve
           olcum/gui.csv içinde kronometreyle ölçülen süre ile okunan sonuç.

GUI girdi tokenı API'nin token sayma ucuyla ölçülür. Ekran görüntüsüyle çalışan bir
ajan her adımda önceki görüntüleri de yeniden gönderdiği için adımlar birikimli toplanır.
Ölçülmeyen hiçbir değer tahmin edilmez; raporda "ölçülmedi" yazar.
"""
from __future__ import annotations

import base64
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE.parent / "src"))

from agent import DEFAULT_MODEL, number_tokens, token_matches  # noqa: E402

MISSING = "ölçülmedi"


def gui_input_tokens(question: str, shots: list[Path], count) -> int:
    """k. adımda soru ve ilk k görüntü gönderilir; bütün adımların toplamı."""
    content = [{"type": "text", "text": question}]
    total = 0
    for shot in shots:
        data = base64.standard_b64encode(shot.read_bytes()).decode()
        source = {"type": "base64", "media_type": "image/png", "data": data}
        content.append({"type": "image", "source": source})
        total += count(content)
    return total


def api_counter(model: str):
    import anthropic

    client = anthropic.Anthropic()
    return lambda content: client.messages.count_tokens(
        model=model, messages=[{"role": "user", "content": content}]
    ).input_tokens


def cell(value, digits: int = 0) -> str:
    return MISSING if value is None else f"{value:.{digits}f}".replace(".", ",")


def ratio(gui, mcp) -> str:
    return MISSING if gui is None or not mcp else f"{gui / mcp:.1f} kat".replace(".", ",")


def build_report(cases: dict, mcp: dict, gui: list[dict], shots_dir: Path, count, model: str) -> str:
    rows, results = [], []
    for entry in gui:
        qid = int(entry["id"])
        case, run = cases[qid], mcp.get(qid)
        shots = sorted((shots_dir / str(qid)).glob("*.png"))
        gui_tokens = gui_input_tokens(case["soru"], shots, count) if shots else None
        gui_seconds = float(entry["sure_sn"].replace(",", ".")) if entry["sure_sn"].strip() else None
        mcp_tokens = run["input_tokens"] if run else None
        mcp_seconds = run["seconds"] if run else None
        rows.append(
            f"| {qid} | {cell(mcp_tokens)} | {cell(gui_tokens)} | {ratio(gui_tokens, mcp_tokens)} "
            f"| {cell(mcp_seconds, 1)} | {cell(gui_seconds, 1)} | {ratio(gui_seconds, mcp_seconds)} |"
        )
        (_, want), = case["beklenen"].items()
        seen = entry["sonuc"].strip()
        gui_ok = MISSING if not seen else (
            "doğru" if any(token_matches(t, want, p) for t, p in number_tokens(seen)) else "yanlış"
        )
        mcp_ok = MISSING if not run else ("doğru" if run["gecti"] else "yanlış")
        mcp_out = cell(run["output_tokens"]) if run else MISSING
        results.append(
            f"| {qid} | {case['konu']} | {mcp_ok} | {gui_ok} | {len(shots) or MISSING} | {mcp_out} |"
        )
    return "\n".join([
        "# Token ve süre karşılaştırması: MCP ve GUI",
        "",
        f"Model: `{model}`. Bu dosyayı `python evals/karsilastir.py` üretir; elle düzenlemeyin.",
        "",
        "## Girdi tokenı ve süre",
        "",
        "| Soru | MCP token | GUI token | GUI/MCP | MCP süre (sn) | GUI süre (sn) | GUI/MCP |",
        "|---|---|---|---|---|---|---|",
        *rows,
        "",
        "## Doğruluk ve ayrıntı",
        "",
        "| Soru | Konu | MCP | GUI | GUI ekran görüntüsü | MCP çıktı tokenı |",
        "|---|---|---|---|---|---|",
        *results,
        "",
        "## Yöntem ve sınırlar",
        "",
        "- MCP değerleri gerçek ajan çalıştırmasından gelir: API'nin bildirdiği girdi tokenı ve uçtan uca süre.",
        "- GUI tokenı, her adımda soruyu ve o ana kadarki bütün ekran görüntülerini gönderen bir ajanın girdi",
        "  tokenıdır; API'nin token sayma ucuyla ölçülür. Sistem komutu, araç tanımları ve çıktı tokenları",
        "  dahil değildir, bu yüzden gerçek maliyetin alt sınırıdır.",
        "- GUI süresi bir insanın G*Power'ı kullanma süresidir (kronometre). Bir GUI ajanının süresi değildir.",
        "- Her soru birer kez ölçülmüştür; süreler ağ ve kullanıcı hızına göre değişir.",
        "- Önbellek (prompt caching) iki kolda da hesaba katılmamıştır.",
        "",
    ])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cases = {c["id"]: c for c in json.loads((HERE / "turkce_sorular.json").read_text(encoding="utf-8"))}
    results = HERE / "sonuclar.json"
    mcp = {}
    if results.is_file():
        mcp = {r["id"]: r for r in json.loads(results.read_text(encoding="utf-8"))}
    with (ROOT / "olcum" / "gui.csv").open(encoding="utf-8-sig", newline="") as f:
        gui = list(csv.DictReader(f))
    model = next(iter(mcp.values()))["model"] if mcp else DEFAULT_MODEL
    shots_dir = ROOT / "olcum" / "gui"
    count = api_counter(model) if any(shots_dir.glob("*/*.png")) else None
    out = ROOT / "reports" / "TOKEN_SURE.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(build_report(cases, mcp, gui, shots_dir, count, model), encoding="utf-8")
    print(f"Yazıldı: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

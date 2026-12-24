# AGENT_COST

## Geliştirme

Araç: Claude Code. Değerler oturum kaydındaki API kullanım alanlarından toplandı.
Kapsam: ajan, değerlendirme seti, motor, CLI, MCP ve testler. Belgelerin yazımı ve sözleşmeye
uyarlama dahil değildir. 24 Aralık 2026, 18.40–19.02 (TSİ).

| Model | API yanıtı | Girdi | Önbelleğe yazılan | Önbellekten okunan | Çıktı |
|---|---|---|---|---|---|
| claude-opus-5-6 | 19 | 44 | 185.198 | 3.438.965 | 54.193 |
| claude-haiku-5-5 (belge indirme) | 6 | 14 | 92.536 | 107.712 | 3.962 |

## Ajanın çalışma maliyeti

Henüz ölçülmedi. `python evals/run_eval.py` her soru için token ve süreyi `evals/sonuclar.json`
dosyasına yazar; MCP ve GUI karşılaştırması `reports/TOKEN_SURE.md` dosyasındadır.

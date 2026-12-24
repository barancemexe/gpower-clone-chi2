# Token ve süre karşılaştırması: MCP ve GUI

Model: `claude-opus-5-6`. Bu dosyayı `python evals/karsilastir.py` üretir; elle düzenlemeyin.

## Girdi tokenı ve süre

| Soru | MCP token | GUI token | GUI/MCP | MCP süre (sn) | GUI süre (sn) | GUI/MCP |
|---|---|---|---|---|---|---|
| 2 | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi |
| 3 | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi |
| 4 | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi |

## Doğruluk ve ayrıntı

| Soru | Konu | MCP | GUI | GUI ekran görüntüsü | MCP çıktı tokenı |
|---|---|---|---|---|---|
| 2 | Sayısal w, 2x3 | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi |
| 3 | Küçük etki, dört haneli N, 3x3 | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi |
| 4 | Post-hoc, 2x2 | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi |

## Yöntem ve sınırlar

- MCP değerleri gerçek ajan çalıştırmasından gelir: API'nin bildirdiği girdi tokenı ve uçtan uca süre.
- GUI tokenı, her adımda soruyu ve o ana kadarki bütün ekran görüntülerini gönderen bir ajanın girdi
  tokenıdır; API'nin token sayma ucuyla ölçülür. Sistem komutu, araç tanımları ve çıktı tokenları
  dahil değildir, bu yüzden gerçek maliyetin alt sınırıdır.
- GUI süresi bir insanın G*Power'ı kullanma süresidir (kronometre). Bir GUI ajanının süresi değildir.
- Her soru birer kez ölçülmüştür; süreler ağ ve kullanıcı hızına göre değişir.
- Önbellek (prompt caching) iki kolda da hesaba katılmamıştır.

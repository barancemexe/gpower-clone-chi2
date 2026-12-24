# chi2-contingency: ki-kare kontenjans tablosu güç analizi

G*Power 3.1.9.7'deki **χ² tests → Goodness-of-fit tests: Contingency tables** ekranının
beş analiz modunu (a-priori, post-hoc, compromise, criterion, sensitivity) yapan araç. Komut satırı, MCP sunucusu ve Türkçe konuşan
bir AI ajanı aynı motoru kullanır.

```
hekim sorusu → src/agent.py → src/mcp_server.py ─┐
                              src/cli.py ────────┴→ src/engine.py
```

## Kurulum ve kullanım

Tek komutla kurulum ve çalıştırma (Python 3.11 veya üstü; CLI'nin başka bağımlılığı yoktur):

```
python -m pip install . && gpower-clone --test chi2-contingency --mode a-priori --w 0.3 --alpha 0.05 --power 0.95 --df 5
```
```json
{"ncp": 19.8, "critical_chi2": 11.070497693516355, "n_total": 220, "actual_power": 0.9502155018970158}
```

Windows PowerShell 5.1 `&&` desteklemez; iki komutu ayrı ayrı çalıştırın. Post-hoc ve sürüm:

```
gpower-clone --test chi2-contingency --mode post-hoc --w 0.3 --alpha 0.05 --n_total 100 --df 5
gpower-clone --version
```

MCP sunucusu yereldir (`python src/mcp_server.py`, stdio). Ajan ise Claude API kullanır:

```
python -m pip install ".[ajan]"
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
python src/agent.py "2x2 tabloda orta etki, alfa 0,05, güç %80; kaç hasta gerekir?"
python evals/run_eval.py
```

Testler: `python -m pip install ".[test]"`, sonra `python -m pytest`.

## Hesap

- λ (ncp) = N·w². Kritik değer, `df` serbestlik dereceli merkezi ki-karenin üst α noktasıdır.
- Güç, merkezi olmayan ki-karenin (df, λ) kritik değeri aşma olasılığıdır.
- A-priori modda güç hedefini karşılayan **en küçük tam sayı N** bulunur: üst sınır ikiye
  katlanır, sonra ikili arama yapılır. Sürekli çözümü yuvarlamaya gerek kalmaz.
- `criterion`: gücü tam olarak verilen değer yapan kritik değer bulunur, α onun merkezi kuyruğudur.
- `compromise`: β/α oranını sağlayan kritik değer bulunur; α, β ve güç ondan çıkar.
- `sensitivity`: istenen güce ulaşan λ bulunur, w = √(λ/N).
- Dağılımlar saf Python ile yazıldı. Sözleşme her çağrıya 2 saniye tanıyor; yalnızca
  `scipy.stats` yüklemek geliştirme makinesinde 1,7–2,1 saniye sürdü. CLI şimdi 0,2–0,3 saniyede
  yanıt veriyor. scipy ve statsmodels testlerde bağımsız karşılaştırma için kullanılıyor.

## Sözleşmeye uyum ve kararlar (`CONTRACT.md` 1.0.0)

Zorunlu ve bonus beş modun hepsi desteklenir. Diğer test aileleri `UNSUPPORTED` döndürür.

| Konu | Karar |
|---|---|
| Tolerans | N tam eşleşir; ondalıklar 1e-6 mutlak **ya da** göreli (bölüm 6). Çıktı yuvarlanmaz. |
| `tails` | Bu ailede yoktur; verilirse `UNKNOWN_PARAM`. |
| `power <= alpha` | **Reddedilir**: `INCONSISTENT`, alan `power`. Gerekçe aşağıda. |
| Çıkış kodu | Kodu sözleşmede tanımlı bütün hatalar 2, beklenmeyen iç hata 1. |
| `NO_SOLUTION` | Sözleşme hangi çıkış koduna düştüğünü açıkça söylemiyor; 2 seçildi. |
| Birden çok hata | Sıra: `test`, `mode`, tanınmayan alan, eksik alan, sonra tablo sırasıyla değerler. |
| `df` 5.0 yazılırsa | Tam sayı değerli olduğu için kabul edilir; 1.5 `INVALID_VALUE` olur. |

**`power <= alpha` neden reddediliyor?** Örneklem sıfırken bile testin reddetme olasılığı α'dır.
Her N için güç α'dan büyüktür; motor kabul etseydi yanıt girdiden bağımsız olarak hep en küçük N
çıkardı. Bu bir örneklem planı değil, hatalı girdi işaretidir. Eşitlik durumu da aynı nedenle
reddedilir. G*Power'ın eşitlikteki davranışı henüz gözlenmedi (`LEDGER.md`, R3).

**En küçük N 2'dir**, çünkü sözleşme `n_total` için bunu alt sınır sayar (R2 ile doğrulanacak).
**N 10¹² değerini aşarsa** `NO_SOLUTION` döner; G*Power'ın kendi sınırı R4 ile gözlenecek.

**MCP katmanı neden `FastMCP` değil?** `FastMCP` tanımadığı alanları sessizce atar ve tür hatalarını
kendi biçiminde döndürür; bu, CLI ile aynı hata yanıtı kuralını bozar. Alt düzey `Server` isteği
motora olduğu gibi iletir. `mcp` paketi, API'si 2.x'te değiştiği için `<2` olarak sabitlenmiştir.

**`compromise` modunda çok büyük N:** α ve β 10⁻²⁹⁰'dan küçükse double ile güvenilir
hesaplanamaz; motor `NO_SOLUTION` döndürür. G*Power'ın bu durumdaki yanıtı R7 ile gözlenecek.

## Ajan hesap yapmaz

Ajan yalnızca `power_analysis` aracını görür. Son yanıttaki her sayı kodla denetlenir;
soruda, araç girdisinde veya çıktısında karşılığı yoksa yanıt atılır ve aracın ham çıktısı gösterilir.
Modelin yaptığı tek dönüşüm girdi çevirisidir: tablo boyutundan df, yüzdeden ondalık, betadan güç,
"küçük/orta/büyük" sözünden Cohen'in 0.1/0.3/0.5
değerleri. Sonuncusu bir varsayımdır ve ajan bunu yanıtta açıkça söyler. Denetimin sınırları: yazıyla yazılmış
sayılar ve 0–10 arası tam sayılar denetlenmez.

Her araç çağrısı `logs/agent_calls.jsonl` dosyasına bir satır olarak yazılır. Sorularda ve loglarda
yalnızca kurgusal senaryolar kullanılır; gerçek hasta bilgisi girilmez.

## Testler

| Dosya | Neyi sınar |
|---|---|
| `tests/test_diff.py` | `oracle/chi2_vectors.csv` içindeki G*Power değerleri. Boş satırlar atlanır. |
| `tests/test_scale.py` | 600 zorunlu mod ve 300 bonus mod vektörü, uç değerler. N statsmodels, gerisi scipy ile. |
| `tests/test_mcp_equivalence.py` | 25 açık vektör ve hata istekleri: CLI ve MCP satırları birebir aynı, değerler tolerans içinde. |
| `tests/test_engine.py`, `tests/test_cli.py` | Girdi doğrulama, hata kodları, `--version`, 2 saniye sınırı. |
| `tests/test_agent.py`, `tests/test_karsilastir.py` | Ajan döngüsü, sayı denetimi, puanlama, rapor. API gerektirmez. |

## Temiz oda

Motor yayımlanmış formüllerden yazıldı. G*Power'ın ikilisi, decompile çıktısı veya bunlardan
türetilmiş kod repoda yoktur; `.gitignore` bunları dışarıda tutar. Bilgilerin kaynağı `LEDGER.md` içindedir.

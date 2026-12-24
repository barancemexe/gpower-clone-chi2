# LEDGER: bilginin kaynağı

- **[REA]** G*Power 3.1.9.7'yi çalıştırıp gözleyerek öğrenilen
- **[DOK]** Yayımlanmış belgeden öğrenilen
- **[AJAN]** AI ajanının önerdiği veya ürettiği; yanında nasıl doğrulandığı yazar

| No | Etiket | Bilgi | Kanıt | Durum |
|---|---|---|---|---|
| 1 | [DOK] | Kontenjans ve uyum iyiliği testlerinde λ = w²N | Faul, Erdfelder, Lang, Buchner (2007), G*Power 3 makalesi, Tablo 6 | Doğrulandı |
| 2 | [DOK] | w, H0 ve H1 hücre olasılıklarından tanımlanır; test Cohen (1988) 7. bölüme dayanır | Aynı makale, Tablo 6 ve "Tests for Proportions" | Doğrulandı |
| 3 | [DOK] | Gerçekleşen güç istenenden biraz büyük olabilir | G*Power 3.1 kılavuzu (1 Haziran 2023), s. 4 | Doğrulandı |
| 4 | [DOK] | Kılavuzda kontenjans tablosu testinin ayrı bölümü yok | Aynı kılavuzun tam metninde arama | Doğrulandı |
| 5 | [DOK] | Arayüz: komut, alan adları, hata kodları, aralıklar | `CONTRACT.md` 1.0.0 | Doğrulandı |
| 6 | [DOK] | K4 ailesinin beş moddaki birer G*Power sonucu | `CONTRACT.md` bölüm 9, eğitmenin G*Power kayıtları | Motor tolerans içinde |
| 7 | [AJAN] | df = (satır−1)(sütun−1) | Standart ki-kare bağımsızlık testi bilgisi | G*Power'da df doğrudan girilir |
| 8 | [AJAN] | En küçük N, ikiye katlama ve ikili aramayla bulunur | `tests/test_scale.py`: 400 a-priori vektörde statsmodels ile tam eşleşme | Doğrulandı |
| 9 | [AJAN] | Saf Python dağılım hesabı yeterince hassas | `tests/test_scale.py`: scipy ile fark zorunlu modlarda (600 vektör) ≤ 1e-10, bonus modlarda (300 vektör) ≤ 1e-8 | Doğrulandı |
| 10 | [AJAN] | `power == alpha` da `INCONSISTENT` sayılmalı | Gerekçe README'de | G*Power davranışı görülecek (R3) |
| 11 | [AJAN] | En küçük N 2'dir | Sözleşmedeki `n_total >= 2` aralığından çıkarım | G*Power davranışı görülecek (R2) |
| 12 | [AJAN] | `mcp` paketi `<2` olmalı | 2.4.1 kurulunca `mcp.server.fastmcp` içe aktarılamadı | Doğrulandı |

## G*Power'da yapılacak gözlemler

Gözlem yapılınca satır yukarıdaki tabloya **[REA]** etiketiyle, tarih ve ekran görüntüsüyle taşınır.

| No | Soru | Vektör |
|---|---|---|
| R1 | Motorun N değerleri G*Power ile tam eşleşiyor mu? | 1–20 |
| R2 | w çok büyükken G*Power'ın gösterdiği en küçük N kaç? Motor 2'de durur. | 15, 16 |
| R3 | `power = alpha` girilince ne oluyor? | — |
| R4 | w çok küçükken (ör. 0.0001) G*Power sonuç veriyor mu, hangi N'den sonra vazgeçiyor? | — |
| R5 | Gerçekleşen güç istenene çok yakınken N yine tam eşleşiyor mu? | 7, 19 |
| R6 | Çok küçük w'de (N ≈ 78 bin) N yine tam eşleşiyor mu? | 14 |
| R7 | `compromise` modunda α ve β aşırı küçükken G*Power ne gösteriyor? Motor `NO_SOLUTION` der. | 36 |

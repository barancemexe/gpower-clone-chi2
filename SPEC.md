# SPEC: chi2-contingency

İlk a-priori, ilk post-hoc ve bonus mod örnekleri G*Power'ın değeridir (`CONTRACT.md` bölüm 9); diğer sayılar
motorun bugünkü çıktısıdır. G*Power ile karşılaştırma `oracle/chi2_vectors.csv` üzerinden yapılır.

```gherkin
# language: tr
Özellik: Ki-kare kontenjans tablosu için güç analizi

  Senaryo taslağı: A-priori modda gereken örneklem
    Diyelim ki mod "a-priori", w <w>, alpha <alpha>, power <power> ve df <df>
    Eğer ki hesap çalıştırılırsa
    O zaman n_total <n> olur
    Ve actual_power <power> değerinden küçük değildir
    Ve n_total bir eksiltilirse güç <power> değerinin altına iner

    Örnekler:
      | w    | alpha | power | df | n    |
      | 0.3  | 0.05  | 0.95  | 5  | 220  |
      | 0.3  | 0.05  | 0.8   | 1  | 88   |
      | 0.3  | 0.05  | 0.8   | 2  | 108  |
      | 0.25 | 0.05  | 0.9   | 2  | 203  |
      | 0.35 | 0.05  | 0.9   | 3  | 116  |
      | 0.1  | 0.01  | 0.95  | 4  | 2433 |

  Senaryo taslağı: Post-hoc modda elde edilen güç
    Diyelim ki mod "post-hoc", w <w>, alpha 0.05, df <df> ve n_total <n>
    Eğer ki hesap çalıştırılırsa
    O zaman power 1e-6 toleransla <power> olur

    Örnekler:
      | w   | df | n   | power     |
      | 0.3 | 5  | 100 | 0.6235846 |
      | 0.3 | 1  | 100 | 0.8508388 |
      | 0.2 | 6  | 200 | 0.5306518 |

  Senaryo: Compromise modu
    Diyelim ki mod "compromise", w 0.3, beta_alpha_ratio 1, n_total 100 ve df 5
    Eğer ki hesap çalıştırılırsa
    O zaman critical_chi2 7.6804954, alpha 0.1747455, beta 0.1747455 ve power 0.8252545 olur

  Senaryo: Criterion modu
    Diyelim ki mod "criterion", w 0.3, power 0.95, n_total 100 ve df 5
    Eğer ki hesap çalıştırılırsa
    O zaman critical_chi2 4.6618452 ve alpha 0.4585253 olur

  Senaryo: Sensitivity modu
    Diyelim ki mod "sensitivity", alpha 0.05, power 0.95, n_total 100 ve df 5
    Eğer ki hesap çalıştırılırsa
    O zaman ncp 19.7801344 ve w 0.4447486 olur

  Senaryo taslağı: Geçersiz girdi
    Diyelim ki geçerli bir a-priori isteğinde <alan> değeri <değer> yapıldı
    Eğer ki hesap çalıştırılırsa
    O zaman hata kodu "<kod>" ve hata alanı "<alan>" olur
    Ve çıkış kodu <çıkış> olur

    Örnekler:
      | alan  | değer       | kod           | çıkış |
      | w     | 0           | OUT_OF_RANGE  | 2     |
      | w     | abc         | INVALID_VALUE | 2     |
      | w     | (verilmedi) | MISSING_PARAM | 2     |
      | w     | 1e-7        | NO_SOLUTION   | 2     |
      | alpha | 1           | OUT_OF_RANGE  | 2     |
      | df    | 1.5         | INVALID_VALUE | 2     |
      | power | 0.05        | INCONSISTENT  | 2     |
      | tails | 2           | UNKNOWN_PARAM | 2     |
      | mode  | bilinmeyen  | UNSUPPORTED   | 2     |

  Senaryo: Beklenmeyen iç hata
    Diyelim ki hesap sırasında beklenmeyen bir hata oluştu
    Eğer ki yanıt yazılırsa
    O zaman stdout'ta tek satır hata JSON'u vardır
    Ve çıkış kodu 1 olur

  Senaryo: CLI ve MCP aynı yanıtı verir
    Diyelim ki geçerli, geçersiz veya desteklenmeyen bir istek var
    Eğer ki istek hem CLI hem MCP üzerinden gönderilirse
    O zaman iki JSON satırı karakteri karakterine aynıdır

Özellik: Türkçe konuşan ajan

  Senaryo: Eksiksiz soru
    Diyelim ki hekim tablo boyutunu, etki büyüklüğünü, alfayı ve gücü verdi
    Eğer ki ajan soruyu yanıtlarsa
    O zaman power_analysis aracı çağrılır
    Ve yanıttaki sonuç araç çıktısından gelir

  Senaryo: Eksik bilgi
    Diyelim ki hekim etki büyüklüğünü vermedi
    Eğer ki ajan soruyu yanıtlarsa
    O zaman araç çağrılmaz
    Ve ajan etki büyüklüğünü sorar

  Senaryo: Model kendi hesabını yanıta yazarsa
    Diyelim ki yanıtta soruda, araç girdisinde veya çıktısında olmayan bir sayı var
    Eğer ki yanıt denetlenirse
    O zaman yanıt atılır
    Ve aracın ham çıktısı gösterilir
```
